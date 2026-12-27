---
id: CASE-11
title: Gaming: the retention that's always bad for new players
area: Gaming
minutes: 75
visual: case11
labs: sql/83_case_gaming.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-11/EVIDENCE.md
summary: Players who installed yesterday can't have come back after seven days. Counted all the same, they ruin the number. And a clever trick that turned out slower.
---
## Phase 1
A studio has a mobile game with 5 million events a day. The producer wants to know: "Was the update on 1 March good?" The dashboard shows a day-7 retention of 25%, and it falls whenever a marketing campaign brings many new players. The marketing team feels blamed.

What do you clarify, and what do you suspect?

### Answer
**Suspicion:** the denominator contains players who installed less than seven days ago. They can't have returned *on day 7* yet. A campaign brings many of those, so the rate falls, without any player behaving differently.

| Question | Why |
|---|---|
| "On day 7" or "within 7 days"? | Two very different numbers |
| What's a day: 24 hours after installing, or the calendar day? | Playing around midnight |
| In which time zone? | Players all over the world |
| What counts as "back": opening the app, or playing? | Notifications open apps |
| How long may a pause be within a session? | 30 minutes is common, but not a law |
| How many people per device, and devices per person? | Who's a "player"? |

**KPIs:** daily players, retention on day 1, 7 and 30, sessions per player, revenue per player.

**About the actual question:** "was the update good?" can't be answered by comparing before and after. In March, there was a campaign too. It needs a test with two groups. I'd say this in the first conversation.

**Freshness:** live for technical problems, daily for everything else. **Reconciliation:** revenue equals the app stores' reports.

**Children** play too. Their data has special rules, so store as little as possible.

## Phase 2
Design the model. Then handle this: **a player gets a new phone, installs the game again and signs in to the old account.** Is that a new player?

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_event` | one action | Raw data, by day |
| `fact_session` | one session | Derived: start, end, actions, revenue |
| `fact_player_day` | one player, one active day | Small and very useful: almost all questions start here |
| `fact_purchase` | one purchase | Amount, currency, store fee, refund |
| `dim_player` | one player | Install date, country, source of the campaign |

`fact_player_day` reduces 5 million events a day to perhaps 400,000 rows. Active players over 7 or 30 days can be counted from it.

**The complication:** installation belongs to the *device*, and retention to the *player*. Before signing in, the new phone is an unknown player who installed today. Afterwards, it's the old one. So:
- The player's install date is the *first* one ever.
- The unknown player is merged into the account, with a mapping table and not by overwriting.
- Yesterday's "new players" changes a bit after the fact. That's right, and the report has a note.

**Daily active players can't be added** over days: who plays on seven days is one player. Sessions and revenue can.

## Phase 3
Write sessions, retention on days 1 and 7, and revenue per player. Data runs until 8 March. Players G7 and G8 installed on the 7th. Show the wrong retention first.

### Answer
**All players in the denominator:**

{{sql:83_case_gaming:wrong_retention}}

{{table:83_case_gaming:wrong_retention}}

Of 8 players, only 4 have had a day 7 at all.

**Correct: only cohorts that are old enough.**

{{sql:83_case_gaming:retention}}

{{table:83_case_gaming:retention}}

The important line is `installed_on + day_n <= date '2026-03-08'`. Combinations that can't be measured yet don't appear, and they aren't 0.

**The total is calculated from the sums,** not as an average of percentages:

{{table:83_case_gaming:retention_total}}

**Sessions,** with a pause of more than 30 minutes as the limit:

{{table:83_case_gaming:sessions}}

G4 played once, from 23:50 to 00:10. By calendar day they "came back on day 1". That's a weakness of the calendar definition. With 24-hour windows it wouldn't happen, but then each player has their own midnight, and daily reports get harder. I'd stay with the calendar day and know the effect.

**Revenue: three denominators, three numbers.**

{{table:83_case_gaming:money}}

## Phase 4
Phones are offline: events arrive up to two days late, and phone clocks are wrong. Write the step from a player's events to sessions. What happens if a late event connects two sessions?

### Answer
{{py:python/cases/rules_3.py:sessions}}

**A late event in between** makes two sessions into one. So sessions can't be numbered and kept for ever. The player's sessions are calculated again. In production, only for the days around the event, since a session never reaches further than a day.

**A session's id** is player plus start time. If the start moves, the old row has to disappear. The runtime replaces all rows of a player at once.

**Wrong clocks:** each event has the phone's time and the time of arrival. If the phone claims to be in the future, use the difference between "sent" (phone time) and "received" (our time) to correct it. Events from 1970 go to quarantine.

**When is a day final?** After two days, more than 99% have arrived (check with arrival times, don't believe it). The dashboard marks the last two days as provisional. Retention for a cohort is published from day 7 + 2.

**Purchases** aren't believed from the phone. They're checked with the app store's server, since manipulated phones send invented purchases.

## Phase 5
Retention for nine different days, over 5 million events. A colleague writes an elegant version: one 64-bit number per player, one bit per active day, then only bit tests. "No join on events any more." It turns out that it's **not** faster. Explain it.

### Answer
| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Simple join | {{CASE-11:1_join_all_events_per_day_n:median}} | {{CASE-11:1_join_all_events_per_day_n:task_s}} | {{CASE-11:1_join_all_events_per_day_n:input_bytes}} | {{CASE-11:1_join_all_events_per_day_n:shuffle_write}} |
| One bitmap per player | {{CASE-11:2_one_bitmap_per_player:median}} | {{CASE-11:2_one_bitmap_per_player:task_s}} | {{CASE-11:2_one_bitmap_per_player:input_bytes}} | {{CASE-11:2_one_bitmap_per_player:shuffle_write}} |

**The simple join does less than one would think.** There are only 200,000 players. Spark sends this table to all tasks, and filters the events *while reading*: is this day exactly install date + n? Most events drop out immediately, and only the hits are shuffled.

**The bitmap** first has to bring together *all* events of each player, before a single question is answered. That's a shuffle for everybody.

So a trick that saves a join replaced something cheap with something more expensive. **Measure before you're proud of it.**

**When is the bitmap still right?** If it's *stored*. Per player and month, one number, calculated once a day from yesterday's events. After that, each question about retention, streaks or active days is answered without the events. The gain comes from reuse and not from the formula.

It also becomes better if there are far more players, so that the table no longer fits into memory on each machine.

For most teams, `fact_player_day` is the better compromise: readable for everyone, and nearly as small.

## Phase 6
Design the page for the producer. The last dashboard had 40 charts. What do they need each morning, and how do you prevent wrong conclusions about the update?

### Answer
**Four numbers:** active players yesterday, retention day 1 and day 7 (last cohort that's complete), revenue. Each with the usual range and not only with yesterday.

**The retention triangle:** one row per install week, one column per day. The lower right corner stays empty. Read it down a column: are newer cohorts better?

**By source:** players from campaigns nearly always return less often. If a campaign is running, the total falls, and each group is stable. That's Simpson's paradox, and it's the marketing team's defence.

**The update:** no line "update 1 March" in a chart with the suggestion that it's the cause. Instead a test page: group with, group without, difference, uncertainty.

**Revenue:** the median is 0, since most people never pay. A few pay a lot. Show the share of the top 1%, or one big buyer looks like a success.

## Phase 7
On Wednesday, daily active players fall by 35%. The support team has no complaints. The app stores show normal downloads. What do you do?

### Answer
1. **Look for the edge.** By app version, system, country, hour. If only one version is missing, it's the sender.
2. **Compare with something independent:** purchases according to the app store, or the number of connections to the game server. If these are normal, people are playing and events are missing.
3. **Typical causes:** a new app version sends an event under a new name; a consent dialogue appears and nobody agrees; events are in quarantine; a certificate has expired.
4. **If the server is quieter as well:** a real outage in a region. Then it's an incident for the game team, now.
5. **Inform:** "35% less *data*, game server normal, revenue normal. Please make no decisions on this number."
6. **Repair:** accept the new name, process the quarantine. What was never sent is lost. Mark the gap in the chart and don't estimate it.
7. **Prevent:** a contract for events, tested in the build of the app. A daily comparison with the server. An alarm per *version* and not only for the total. A new version starts with 1% of players, and there's little data to compare.

## Phase 8
Defend it. "Everything in real time, please. Other studios have it. And why don't you use a ready-made analytics product?"

### Answer
- **Real time:** for technical health, yes: crashes, sign-ins, purchases per minute. For retention it makes no sense; day 7 takes seven days. Live revenue is fun to watch and doesn't change a decision.
- **A ready-made product:** good for the start, and I'd recommend it to a small studio. Limits: price per event, definitions you can't look into, and revenue that doesn't fit the store's report. From a certain size on, keep raw events yourself *and* use the product for quick questions.
- **Then** both have different numbers for "active". Decide which is official.
- **Volume:** 5 million a day are small. At 5 billion, I'd sample unimportant events, by *player* and not by event, so that sessions stay complete.
- **Limits:** retention says that people come back, not that they enjoy it. Aggressive notifications raise it, and uninstalls rise later.
- **Responsibility:** the same data can find people who spend too much. I'd suggest a limit and a warning, before a regulator does.

## Cards
- Q: [Trap] Day-7 retention over all players. What's wrong? | A: Players who installed less than seven days ago can't have returned on day 7. Leave them out.
- Q: [Definition] Retention "on day 7" and "within 7 days": what's the difference? | A: Active exactly on that day, or at any time until then.
- Q: [Correctness] A late event lies between two sessions. What happens? | A: It can connect them. Calculate the player's sessions again.
- Q: [Performance] A bitmap per player was slower than a simple join. Why? | A: The join filtered events while reading. The bitmap had to shuffle all events first. It pays off if it's stored and reused.
- Q: [Analysis] Retention falls during a campaign. What do you check? | A: Each source alone. The mixture may have changed and not the behaviour.
- Q: [Aggregation] Can daily active players be added up to a weekly number? | A: No. A player who's active on seven days is one player.
- Q: [Incident] Active players fall by 35%. How do you separate missing data from missing players? | A: With an independent source, such as the game server or the store's purchases.

## References
- [Spark: bitwise and bitmap functions](https://spark.apache.org/docs/latest/sql-ref-functions-builtin.html#bitwise-functions)
- [Simpson's paradox (Wikipedia)](https://en.wikipedia.org/wiki/Simpson%27s_paradox)
- [Retention rate (Wikipedia)](https://en.wikipedia.org/wiki/Retention_rate)
