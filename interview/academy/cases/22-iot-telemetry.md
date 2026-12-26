---
id: CASE-22
title: IoT: the average of the readings isn't the average temperature
area: Industrial telemetry
minutes: 75
visual: case22
labs: sql/79_case_iot.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-22/EVIDENCE.md
summary: Sensors send more often when something is wrong, and nothing when they're broken. Weight by time, and say what you don't know.
---
## Phase 1
A company transports vaccines in 5,000 refrigerated containers. Each has a sensor: every 10 minutes normally, every minute when it's too warm. The law says: not above 8 °C for longer than 30 minutes in total. The quality manager sees an "average temperature" of 7.1 for a container that was fine nearly all the time.

Sensors lose their connection and send the missing readings later. What do you ask, and where's the mistake?

### Answer
**The mistake:** the average of *readings*. In four warm minutes the sensor sent as many values as in 40 cold ones. The warm phase counts much more than it lasted.

| Question | Why |
|---|---|
| Average over readings or over time? | The core of the case |
| How long is a reading valid if the next one is missing? | After an hour of silence, we know nothing |
| What does "in total 30 minutes" refer to: trip, day, container? | It's the legal limit |
| How late can readings be? | When is a trip finally judged? |
| Whose clock counts: the sensor's or ours? | Sensors have bad clocks |
| What happens if data is missing? | "Unknown" can mean that goods are destroyed |

**KPIs:** minutes above the limit, share of time that's covered by data, number of silent sensors.

**Two different times:** the driver needs an alarm within two minutes. The certificate for the trip needs *completeness* and may take a day.

**Volume:** 5,000 sensors are 0.7 to 7 million readings a day. That's little. **History:** ten years, unchangeable, for the authorities.

**Reconciliation:** each trip has a certificate, or a reason why not.

## Phase 2
Design the model. Then handle this: **a sensor is replaced in the middle of a trip. For 20 minutes, both send, with different values.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_reading` | one reading | Sensor, time measured, time received, value. Raw and unchanged |
| `fact_span` | one sensor, one value, from–to | Derived. Duration can be added |
| `fact_trip` | one trip | Minutes above the limit, minutes known, result |
| `dim_sensor` | one version of a sensor | Calibration, type |
| `bridge_installation` | which sensor in which container, from–to | |

The span is the useful form. "How long above 8 degrees?" becomes a sum of durations.

**The complication:** readings belong to the *sensor*, and trips to the *container*. The installation, with its dates, connects them. During an overlap there has to be a rule: does the new sensor count, or the higher value? For vaccines, I'd take the higher one, for safety, and record that this was done. It's a decision for the quality department.

**Never delete the raw readings of the old sensor.** If the certificate is challenged, both are evidence.

Temperatures can't be added. Duration and degree-minutes (temperature × minutes) can, and the average follows from them.

## Phase 3
Write average temperature, minutes above 8 degrees, and the share of the hour that's covered. T1 was warm for a short time and sent one reading twice. T2 was silent from 00:10 to 00:50. First show the average that alarmed the quality manager.

### Answer
**The simple average:**

{{table:79_case_iot:wrong_average}}

T1 seems to be close to the limit. T2 looks perfect.

**From points to spans: a reading is valid until the next one, but for 10 minutes at most.**

{{sql:79_case_iot:intervals}}

{{table:79_case_iot:intervals}}

`distinct` removes the reading that was sent twice. Even if it stayed, it would have a duration of 0. Weighting by time is robust against duplicates; counting isn't.

**Weighted:**

{{sql:79_case_iot:weighted}}

{{table:79_case_iot:weighted}}

- **T1:** 4.5 degrees on average, and 4 minutes too warm. Harmless.
- **T2:** 5.0 degrees, but we know only half of the hour. That's the container to worry about. The simple average gave it the better mark.

**Without the 10-minute limit,** the reading from 00:10 would be valid until 00:50, and coverage would be 100%. The gap would be invisible. How long a value may be used is a decision, and it belongs in the documentation.

## Phase 4
Readings arrive late, twice, in bundles, and some are nonsense, such as 999 degrees. Write the step from readings to spans. When may the trip's certificate be issued?

### Answer
{{py:python/cases/rules_2.py:spans}}

- **The same time twice:** one reading remains. With different values, the higher id wins, always the same one. Count such cases, since they point to a broken sensor.
- **A late reading** splits an existing span in two. So the sensor's spans are calculated again, and not appended.
- **999 degrees:** rejected with a reason. It must not count as "warm", nor as "all is well". The time around it becomes a gap.
- **A value that never changes** is suspicious as well. A sensor that reports exactly 4.0 for eight hours may be frozen in the literal sense. That's a check over several readings, so it's outside this function.

**The certificate** may be issued when one of these is true:
1. The sensor has confirmed that its memory is empty, so nothing more will come.
2. 24 hours have passed since the end of the trip. After that, gaps are final.

Arrival times tell you how long to wait: here one of T2's readings arrived 80 minutes late.

{{table:79_case_iot:known_when}}

**For the alarm** within two minutes there's a separate path: a stream, working by arrival, without waiting. It can be wrong, and it's corrected later.

## Phase 5
For the monthly report, a job creates one row per sensor and minute, and fills gaps with the last value. 5,000 sensors × 10,000 minutes. It takes half a minute for only 500,000 readings. What's the alternative?

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| One row per minute | {{CASE-22:1_one_row_per_minute:median}} | {{CASE-22:1_one_row_per_minute:task_s}} | {{CASE-22:1_one_row_per_minute:input_bytes}} | {{CASE-22:1_one_row_per_minute:shuffle_write}} |
| Time until the next reading | {{CASE-22:2_time_until_the_next_reading:median}} | {{CASE-22:2_time_until_the_next_reading:task_s}} | {{CASE-22:2_time_until_the_next_reading:input_bytes}} | {{CASE-22:2_time_until_the_next_reading:shuffle_write}} |

From 500,000 readings, the first version makes **50 million** rows, only to add them up again. Each one is created, joined, sorted and filled with a window.

The second asks for each reading: *how long was it valid?* `lead()` gives the time of the next one, and `least(…, 60)` limits it. Value × duration, added up. The same result, with one row per reading.

The shuffle of the second is *larger*: a few megabytes against almost nothing, since the first version arranges its rows by sensor before it multiplies them. It's still about 65 times as fast. **Shuffle isn't always the bottleneck.** Here it's the number of rows that pass through the window.

**When is a grid right?**
- If two sensors have to be compared minute by minute
- If a chart or a model needs equal distances. Then the grid should be as coarse as the question allows, and be created last
- For few sensors and short periods

The pattern is the same as for bank balances and stock levels: keep intervals, and don't store what doesn't change.

## Phase 6
Design two views: one for the dispatcher at night with 5,000 containers, and the certificate that goes to the authority.

### Answer
**Dispatcher:** only what needs action. Three groups:
1. *Too warm now*, by minutes already used up of the 30
2. *Silent*, by time since the last reading. Silence is an alarm too
3. *Soon*: rising temperature

A map with 5,000 green dots helps nobody. If all is well, the page is nearly empty and says "4,987 containers reported in the last 15 minutes".

**Certificate:** the result in one sentence. Minutes above 8 degrees, minutes known, longest gap. A chart over the trip, with gaps drawn as **gaps** and not connected by a line. Below it: sensor, calibration date, version of the rule, time of the calculation.

A line across a gap claims a measurement that never took place. Many chart tools do this by default, so switch it off.

**Averages** appear in neither of the two as the main number. A container can be at 5 degrees on average and still have been at 15 for half an hour.

## Phase 7
At 03:00, 1,200 containers report at the same time that they're too warm, all with exactly 12.0 degrees. The dispatcher wants to turn the lorries around. What do you advise?

### Answer
1. **Take it seriously, and doubt it.** 1,200 at once with an identical value isn't physics. But don't switch the alarm off; perhaps some are real.
2. **What do they share?** Sensor type, software version, region, network. Probably one update at 03:00.
3. **Look at the raw values.** Did the unit change? 12.0 could be a default value, or 53.6 °F converted wrongly.
4. **Find an independent witness:** the cooling unit's own display. Ask three drivers to look. That takes five minutes, and it's better evidence than any query.
5. **Advice to the dispatcher:** don't turn around, check at the next stop, and watch containers with *different* values as usual.
6. **Data:** mark the readings since 03:00 from this version as "unreliable", and don't delete them. The time counts as a gap until it's clear.
7. **Repair:** the manufacturer rolls the update back. If the conversion was wrong and can be reversed exactly, calculate again, with a note in the certificate.
8. **Prevent:** updates in groups, 50 first. An alarm for "many sensors with an identical value". The software version is stored in each reading.

If cooled goods are really in doubt, the quality manager decides, not the data team.

## Phase 8
Defend it. "Why not a time-series database? Why don't you fill gaps with the average? And why do you keep every reading for ten years?"

### Answer
- **Time-series database:** good for the dispatcher's live view and for the last days. For ten years, trips, customers and certificates, a lakehouse with Parquet is cheaper and easier to join. I'd use both only if the live view needs it. 7 million rows a day aren't a reason yet.
- **Filling gaps:** acceptable for a chart, if it's marked. Never for a certificate. It would turn "we don't know" into "it was fine", and that's precisely the case the law is about.
- **All readings:** the law demands evidence, and rules change. If the limit becomes 7 degrees, old trips can be judged again. Compressed, that's a few hundred gigabytes in ten years, so cheap.
- **Calculating on the sensor itself:** useful for the alarm if there's no network. The raw values must still come later.
- **Limits:** the sensor measures at *one* place. It can be warmer by the door. No data model solves that.
- **Security:** a manipulated sensor would be a way to sell spoiled goods. Readings are signed, and raw data can't be changed afterwards.
- **Scaling:** by day and sensor. Late readings make it necessary to rewrite old days, for up to a few days back.

## Cards
- Q: [Trap] A sensor sends more often when it's warm. What's wrong with avg(temp)? | A: Warm periods count more than they lasted. Weight each value by its duration.
- Q: [Technique] How do you turn readings into durations? | A: lead() for the next time, limited to a maximum validity.
- Q: [Correctness] A sensor is silent for 40 minutes. What was the temperature? | A: Unknown. Report the share of time that's known.
- Q: [Performance] One row per sensor and minute, filled with the last value. Alternative? | A: Multiply each reading by the time until the next one. No additional rows.
- Q: [Robustness] Why is weighting by time immune to duplicate readings? | A: A duplicate has a duration of 0.
- Q: [Chart] How do you draw a gap in the data? | A: As a gap. A connecting line claims a measurement that didn't happen.
- Q: [Incident] 1,200 sensors report exactly the same value. What do you suspect? | A: A software update or a default value. Ask for an independent witness.

## References
- [Spark: window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
- [Apache Flink: timely stream processing](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/)
- [WHO: vaccine storage and cold chain](https://www.who.int/teams/immunization-vaccines-and-biologicals/essential-programme-on-immunization/supply-chain)
