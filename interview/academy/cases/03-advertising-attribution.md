---
id: CASE-03
title: Advertising: every channel claims the same sale
area: Marketing measurement
minutes: 75
visual: case03
labs: sql/21_ads_attribution.sql, python/cases/rules.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-03/EVIDENCE.md
summary: Channel revenue adds up to more than the company sold. Choose one touch, keep the unattributed, and survive a bot.
---
## Phase 1
Marketing adds up the revenue reported by its advertising channels and gets 43% more than the company sold. The CMO wants to move budget next week and asks for "correct attribution".

Sources: ad impressions and clicks from three platforms (billions of rows a month, late by up to 48 hours), and web conversions. What do you ask, and what do you tell the CMO this system can't answer?

### Answer
| Question | Why it matters |
|---|---|
| Which rule: last click, position-based, data-driven? | This is a business decision, not a data finding |
| How long are the click and view windows? | Longer windows always move credit toward advertising |
| Does a view count when there was a click? | Decides whether display looks good |
| Is the credited date the conversion or the touch? | Return on spend compares revenue with cost of the *touch* date |
| How do we join a person across devices, and with what consent? | Sets the ceiling on what can be attributed |
| How late may data be before we freeze a day? | Trades freshness for stability |

**Assumptions:** last click within 7 days, otherwise last view within 1 day, otherwise *unattributed*; conversion date reporting; a day is provisional for 48 hours.

**What it can't answer:** whether the advertising *caused* the sale. Someone who searches for the brand by name may have bought anyway. That needs an experiment, such as a holdout group or a geographic test. I'd say this before the budget moves.

**Reconciliation:** attributed plus unattributed revenue equals total conversion value, always.

**Privacy:** process only consented identifiers, keep raw events for a limited time, and report no small groups.

## Phase 2
Design the model. A conversion may have forty touches or none. Then handle this: **the CMO wants to compare last-click with position-based attribution, side by side.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_touch` | one impression or click | Event time and arrival time; campaign and cost keys |
| `fact_conversion` | one conversion | The value lives here and nowhere else |
| `fact_attribution` | one conversion, one **model**, one credited touch | `weight`; weights sum to 1 per conversion and model |
| `fact_spend` | one campaign per day | From the platform's billing report, at its own grain |
| `dim_campaign` | one campaign version | Type 2; campaigns are renamed and moved |

**The complication** is a many-to-many relation, so it becomes a weighted bridge. Last click is a bridge with one row of weight 1. Position-based has several rows. Unattributed is an explicit row with weight 1, so no revenue disappears.

The danger: a report that forgets to filter by `model` doubles revenue. Give the bridge no default; the semantic layer requires exactly one model to be selected.

Never join spend to conversions by row. Aggregate both to campaign and day first.

## Phase 3
Write last-touch attribution under the agreed rule. Include a conversion with no touches, one with several, and one exactly at the 7-day boundary. First show the query that produces the CMO's inflated number.

### Answer
**The inflated version: join every eligible touch.**

{{sql:21_ads_attribution:wrong_join_every_touch}}

{{table:21_ads_attribution:wrong_join_every_touch}}

The channels add up to 400, but the company sold:

{{table:21_ads_attribution:total_conversion_value}}

Two errors work in opposite directions: V1 is counted three times, and V4 and V5 are lost by the inner join.

{{table:21_ads_attribution:candidate_rows}}

**Correct: one winner per conversion, chosen by an explicit order.**

{{sql:21_ads_attribution:last_touch}}

{{table:21_ads_attribution:last_touch}}

- V1: the view was later, but a click beats a view. That's the rule, written in the `order by`.
- V3: exactly 7 days, included because the comparison is `>=`. Agree on this and test it.
- V5: the same user's old click is outside the window. Unattributed.
- `touch_id` breaks ties, so a rerun chooses the same winner.
- The window conditions are in the `on` clause. In `where`, they'd remove the unattributed conversions.

{{table:21_ads_attribution:by_channel}}

This adds up to 280. That equality is the test to ship.

## Phase 4
Touches arrive up to 48 hours late, so a conversion attributed on Monday may have a different winner on Wednesday. Build the incremental step.

### Answer
Recompute per user. A late touch can only change that user's conversions, so the affected key is `user_id`, and the rule stays a pure function:

{{py:python/cases/rules.py:attribute}}

The runtime is the same one as in the other cases: store by id and version, rebuild affected keys, commit once. A test shuffles touches and conversions into random batches, so a touch often arrives *after* its conversion, and the final result is always the same.

- **Validation:** unknown touch types and unreadable timestamps are quarantined. A new `kind` from a platform shows up as a rising quarantine count, not as missing revenue.
- **Restatement policy:** results are provisional for 48 hours, then frozen. Later changes go to a separate "late adjustments" figure. Otherwise last month's numbers move for ever and nobody trusts them.
- **Privacy deletion:** a tombstone removes the user's facts; their conversions stay as unattributed revenue, without the identifier.
- **Production limits:** rebuilding a user with a million touches is slow. Keep only touches inside the longest window plus the allowed lateness, and cap or exclude bots before this step.

## Phase 5
In Spark, the last-touch query joins touches to conversions on `user_id` with a time condition, then ranks. One user, a bot, has 50,000 touches and 1,000 conversions. What happens, and how do you restructure the query?

### Answer
The time condition is evaluated *per matching pair*. For the bot alone that's 50,000 × 1,000 = **50 million pairs**, all in one task, because they share one key. This isn't only skew in input. The join multiplies.

Restructure so that nothing multiplies: put touches and conversions into one stream per user, sort by time, and carry the last touch forward.

```sql
last_value(channel, true) over (partition by user_id order by ts, is_conv, id
  rows between unbounded preceding and current row)
```

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Slowest task, main stage (ms) | Task time (s) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Join every touch, then rank | {{CASE-03:1_join_every_touch_then_rank:median}} | {{CASE-03:1_join_every_touch_then_rank:dur_max}} | {{CASE-03:1_join_every_touch_then_rank:task_s}} | {{CASE-03:1_join_every_touch_then_rank:shuffle_write}} |
| Union and `last_value` | {{CASE-03:2_union_and_last_value:median}} | {{CASE-03:2_union_and_last_value:dur_max}} | {{CASE-03:2_union_and_last_value:task_s}} | {{CASE-03:2_union_and_last_value:shuffle_write}} |

Look at the first row: one task took nearly the whole runtime, while the shuffle is about the same size in both variants. Shuffle volume doesn't reveal this problem. Of all the pairs compared, {{CASE-03:1_join_every_touch_then_rank:rows_SortMergeJoin}} passed the time condition and had to be ranked, for 100,000 conversions. The plan shows only the rows that passed, so the rejected pairs are invisible there: you see them as CPU time in one task.

The results are identical. The union version touches each event once, so its cost is a sort: `n log n` instead of touches × conversions.

It's still skewed: the bot's rows are still one partition. That's now a 51,000-row sort and not a 50-million-row product. Excluding bots remains the better business answer. The lab uses a single touch type; the click-over-view rule needs two `last_value` columns, one per type.

## Phase 6
Design the page the CMO uses to move budget. What do you show beside return on ad spend, and what do you refuse to show?

### Answer
| Element | Content |
|---|---|
| Header | Total conversion value, with the attributed and unattributed share |
| Main visual | Revenue, spend and return per channel; provisional days shaded |
| Selector | Exactly one attribution model, its name in the title |
| Beside it | The same channel under the second model. A large difference means the decision depends on the rule |

I'd refuse to add up the platforms' own claims, and to show a channel ranking without the "attribution isn't causation" note next to it. Return on spend is a ratio of sums. Averaging it over campaigns gives tiny campaigns the same weight as large ones.

## Phase 7
On Thursday, social revenue drops 60% overnight. Total conversion value is normal. Unattributed is up by the same amount. The pipeline is green. What do you do?

### Answer
1. **Use the identity.** Total unchanged and unattributed up means touches are missing or don't match. Conversions are fine, so it isn't a sales problem. Tell the CMO not to cut social today.
2. **Split the possibilities:** did touches stop arriving, arrive late, or stop joining? Count touches per platform per arrival hour, then the share whose `user_id` appears in conversions, then the quarantine by reason.
3. **Likely causes:** a delayed export; a changed field, such as a new `kind`; a changed identifier format; a consent change that removed ids. The first recovers by itself, the last never does.
4. **Recover:** for late data, load it; affected users are rebuilt. For a changed format, fix the parser and replay the quarantine, which is why it keeps the raw record.
5. **Prevent:** alert on the unattributed share per platform, on touch volume against the same weekday, and on the match rate. "The job succeeded" wasn't a useful signal.

## Phase 8
Defend it. "Why not let the ad platform do attribution? Why not real time? Why not machine-learned attribution?"

### Answer
- **The platforms' own numbers:** each sees only its own touches and may claim any sale it touched, which is where the 43% comes from. They're useful inside one platform, and can't be added.
- **Real time:** data is up to 48 hours late, so a live number would be precisely wrong. I'd stream spend and delivery, where a fault costs money by the hour, and keep attribution daily.
- **Learned models:** they fit the bridge without changes, since a model is another set of weights. But they're harder to explain and need stable data. I'd start with a rule, run experiments, and use those to check the model.
- **Limit:** without consented identifiers, person-level attribution keeps shrinking. For long-term budget decisions, plan for experiments and aggregate media-mix models.
- **Scaling:** cost follows touches. Aggregate old impressions, keep clicks, partition by event date and cluster by user.

## Cards
- Q: [Diagnosis] Channel revenue adds up to more than total sales. First hypothesis? | A: One conversion is credited to several touches. Count eligible touches per conversion, then compare the sum with total conversion value.
- Q: [Correctness] Why put the attribution window in ON and not WHERE? | A: In WHERE it filters out the null-extended rows, so conversions without a touch vanish instead of becoming unattributed.
- Q: [Architecture] How do you support several attribution models at once? | A: A bridge with conversion, model, touch and weight. Weights sum to 1 per conversion and model, and a report must select one model.
- Q: [Performance] One user has 50,000 touches and 1,000 conversions. Why is the range join slow? | A: All 50 million pairs share one key, so one task produces and filters them. A union with last_value sorts the 51,000 rows instead.
- Q: [Diagnosis] Social revenue falls, unattributed rises equally, total is flat. What does that rule out? | A: A sales problem. Touches are missing, late or no longer match.
- Q: [Trap] Does last-click attribution show which channel caused the sale? | A: No. It assigns credit by a rule. Causation needs an experiment, such as a holdout.

## References
- [Spark: window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
- [Spark: optimizing skew join](https://spark.apache.org/docs/latest/sql-performance-tuning.html#optimizing-skew-join)
