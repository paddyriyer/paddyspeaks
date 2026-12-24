---
id: CASE-18
title: Streaming media: a day with 27 hours of viewing
area: Events and intervals
minutes: 75
visual: case18
labs: sql/24_streaming_watch.sql, python/cases/rules.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-18/EVIDENCE.md
summary: Overlapping devices, an islands query that is almost right, and two definitions of watch time that both have a customer.
---
## Phase 1
A video service reports that some profiles watch 27 hours in a day. Product, Content and Finance each use "watch time": to improve recommendations, to value a series, and to pay rights holders.

Players send a heartbeat every 30 seconds. Phones can be offline for days. There are 80 million profiles. What do you ask?

### Answer
| Question | Why it matters |
|---|---|
| Is watch time the sum of streams, or the time a person was watching? | Two devices for one hour is 2 hours or 1 hour |
| Do paused, buffering, muted or background playback count? | Rights contracts often define this precisely |
| Is speed-adjusted playback measured in content time or clock time? | 1.5× speed separates them |
| Which day gets a stream that crosses midnight, in which time zone? | Decides daily totals |
| How late may offline data arrive, and are paid periods closed? | Royalties can't change silently |
| Who may see viewing at profile level? | Viewing history is sensitive, and some profiles belong to children |

**The key decision:** there are two metrics and both are right. **Stream minutes** (every stream counts) for payments and network capacity. **Viewing minutes** (overlaps counted once) for engagement. Give them different names and never publish a plain "watch time".

**Reconciliation:** stream minutes are at least viewing minutes for every profile and day, and viewing never exceeds 24 hours.

## Phase 2
Design the model from heartbeat to dashboard. Then handle this: **one account with four profiles, and a family member who watches on someone else's profile.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `event_heartbeat` | one heartbeat | Raw, short retention, position and player state |
| `fact_play` | one play session on one device | Start, end, title, device. Stream minutes are **additive** |
| `fact_viewing_interval` | one uninterrupted viewing period of one profile | After merging overlaps |
| `agg_profile_day` | one profile, one local day | Both metrics; split at midnight |
| `dim_title`, `dim_device`, `dim_profile` | | Profile belongs to an account, with history |

Viewing minutes add over days and profiles, but **not over titles or devices**. If a profile watched two titles at once, each title has the full hour, while the profile watched only one. Publish that restriction with the metric.

**The complication:** we measure profiles, not people. The model can't discover who holds the remote control. Say so in the definition, and don't merge profiles into an account by adding viewing minutes: overlapping *profiles* are probably different people, so there a sum is right.

## Phase 3
Write viewing minutes per profile from play sessions that overlap, contain one another and cross midnight. Most candidates write an islands query with `lag()`. Show why it fails.

### Answer
Stream minutes, the plain sum:

{{table:24_streaming_watch:stream_minutes}}

**The plausible islands query:** a new island starts if the play begins after the *previous row's* end.

{{sql:24_streaming_watch:wrong_lag_islands}}

{{table:24_streaming_watch:wrong_lag_islands}}

Close, and wrong by 10 minutes. Look at each play for P1:

{{table:24_streaming_watch:running_end}}

S3, a five-minute tablet play, lies *inside* S2. When S4 starts at 21:20, the previous row ended at 20:50, so `lag` sees a gap. But S2 is still running until 21:30.

**Correct: compare with the latest end seen so far.**

{{sql:24_streaming_watch:viewing_minutes}}

{{table:24_streaming_watch:viewing_minutes}}

P1 watched from 20:00 to 21:40 and from 22:00 to 22:30: 130 minutes.

**Midnight.** P2's 30 minutes belong to two days. Assigning by start date would give one day all of it:

{{sql:24_streaming_watch:split_at_midnight}}

{{table:24_streaming_watch:split_at_midnight}}

**Peak concurrent streams**, for the plan limit: a start is +1 and an end is −1. Ends sort before starts at the same instant, so back-to-back plays don't count as two.

{{table:24_streaming_watch:peak_concurrency}}

## Phase 4
A phone reconnects after three days and uploads its plays. One fills the gap between two existing intervals, so two become one. Build the incremental step.

### Answer
Adjusting stored intervals in place is error-prone: a late play may extend one, join two, or change nothing. Keep the plays, and rebuild the profile:

{{py:python/cases/rules.py:viewing_intervals}}

`max(...)` on the end is the Python form of the running maximum. Remove it, and the test against SQL fails for the nested play.

**Validation** has a rule for this domain:

{{py:python/cases/rules.py:check_play}}

A player that crashes never sends a stop, and a "72-hour play" is the result. Quarantine it, or better, close the session at the last heartbeat plus one interval.

**Scope of the rebuild.** The lab rebuilds the whole profile. In production, take only plays near the late one: go back until a gap is found. Because intervals can't cross a gap, nothing before it can change.

**Late data and money.** For engagement, restate the day. For royalties, a closed period stays closed and the minutes go to the current period as an adjustment, visible as its own line.

## Phase 5
An engineer avoids the interval logic: explode every play into one row per minute, then count distinct minutes per profile. It's correct and easy to read. What's the cost, and when would you accept it?

### Answer
It gives the right answer, and overlaps disappear by themselves. The price is volume: 800,000 plays become {{CASE-18:1_one_row_per_minute:rows_Generate}} minute rows, and `distinct` must shuffle and hash them.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Shuffle written (MB) |
|---|---:|---:|---:|
| One row per minute, `distinct` | {{CASE-18:1_one_row_per_minute:median}} | {{CASE-18:1_one_row_per_minute:task_s}} | {{CASE-18:1_one_row_per_minute:shuffle_write}} |
| Merge intervals with windows | {{CASE-18:2_merge_intervals:median}} | {{CASE-18:2_merge_intervals:task_s}} | {{CASE-18:2_merge_intervals:shuffle_write}} |

The exploded version also spilled {{CASE-18:1_one_row_per_minute:disk_spill}} MB to disk, because `distinct` keeps a hash table of profile-minutes.

Both return the same total. The exploded version also depends on the unit: at second precision it has 60 times as many rows, while the interval version doesn't change at all.

In the interval plan, both window steps and the grouping partition by profile, so they share one shuffle: the final plan has a single `Exchange hashpartitioning(profile_id, 8)`, plus a tiny one to combine the total.

I'd accept the simple version for a one-off analysis of a sample, and as an independent test of the interval query. That's exactly how the lab uses it.

## Phase 6
Design one page that serves Product, Content and Finance without letting them compare the wrong numbers.

### Answer
| Audience | Metric | Shown as |
|---|---|---|
| Product | Viewing minutes per active profile | Weekly trend, by country |
| Content | Stream minutes and completion rate per title | Ranking, with days since release |
| Finance | Qualified stream minutes per contract period | Closed total, plus late adjustments |

Each title carries its metric's full name. Viewing minutes can't be split by title in the semantic layer; the tool returns nothing rather than a number that doesn't add up. A data-quality line shows quarantined plays, and the share of minutes that arrived more than 48 hours late.

The median is more honest than the mean for viewing per profile, because a few profiles stream all day.

## Phase 7
After a mobile app release, viewing minutes rise 9% in two days. Product is delighted. You're not sure. What do you check?

### Answer
1. **Is the rise where the release is?** Split by app version and platform. If only the new version on one platform moved, it's either the release or its instrumentation.
2. **Compare with something independent:** bytes delivered by the content network, or play starts. Real viewing needs both. Minutes up with flat bytes means a counting change.
3. **Look at the shape:** average session length, share of sessions ending exactly at a round length, heartbeats per minute, sessions with no stop event.
4. **Likely causes:** the app no longer reports "paused"; background playback now counts; heartbeats are sent twice under new session ids, which raises stream minutes but not viewing minutes. The two metrics behave differently, which helps the diagnosis.
5. **Act:** mark both days as under review *before* the number is used in a presentation. Fix the player or adjust the rule, then rebuild from raw heartbeats, which is why their retention must cover the investigation time.
6. **Prevent:** a contract test for player events in the release process, and an alert on minutes per delivered gigabyte.

## Phase 8
Defend it. "Why two metrics? Executives want one." "Why not count in the player and send totals?" "Why not do all of this in the stream processor?"

### Answer
- **One metric:** I'd put viewing minutes on the executive page and stream minutes in the contract reports. One *name* for two definitions is what caused this meeting.
- **Totals from the player:** less data, and nothing can be recalculated. A device doesn't know what other devices were playing, so it can't remove overlaps, and an error in one app version would be permanent.
- **Everything in the stream processor:** a session window handles a gap of minutes, not a phone that returns after three days. State for 80 million profiles over days is expensive. I'd use streaming for the concurrent-stream limit, which needs seconds, and a batch rebuild for minutes.
- **Growth:** cluster plays by profile and partition by day. The merge is one sort per profile, so it scales with cores. A hot profile, such as a television in a shop, is found by the 24-hour rule and excluded.
- **Weakest point:** we infer attention from playback. A sleeping viewer counts. The service's "are you still watching?" prompt is a product decision that also changes this metric.

## Cards
- Q: [Trap] An islands query uses lag(end) to detect gaps. When does it fail? | A: When a short interval lies inside a longer one. Use the running maximum of all earlier ends.
- Q: [Definition] Stream minutes versus viewing minutes? | A: Stream minutes add every stream. Viewing minutes count overlapping streams of a profile once. Name both.
- Q: [Correctness] Can viewing minutes be added over titles? | A: No. If two titles played at once, both have the full time, while the profile has it once.
- Q: [Correctness] For peak concurrency, a stream ends at the moment another starts. Which event sorts first? | A: The end, so back-to-back plays don't count as two at once.
- Q: [Performance] Cost of exploding plays into minutes to remove overlaps? | A: Rows grow with duration and precision, and all must be shuffled for distinct. Interval merging costs one sort of the plays.
- Q: [Diagnosis] Watch minutes rise 9% after an app release. Which independent figure do you check? | A: Bytes delivered or play starts. If those are flat, the measurement changed, not the viewing.

## References
- [Spark: window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
