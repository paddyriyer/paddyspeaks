---
id: CASE-13
title: Fraud: the model that could see the future
area: Machine-learning data
minutes: 75
visual: case13
labs: sql/23_fraud_features.sql, python/cases/rules.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-13/EVIDENCE.md
summary: Excellent offline, useless in production. Point-in-time features, labels that arrive weeks later, and one card with 4,000 payments.
---
## Phase 1
A payment company's new fraud model finds 94% of fraud in testing and 51% in production. (These two numbers are invented for the case.) The data science lead suspects "data drift" and asks you to rebuild the feature pipeline.

Scoring must answer within 50 ms. Fraud is confirmed by chargebacks, usually weeks later. What do you ask?

### Answer
The gap existed from the first day, so drift isn't my first hypothesis. Training data that contains information unavailable at scoring time is.

| Question | Why it matters |
|---|---|
| At which instant is the model called, before or after authorisation? | Defines what "known" means |
| Were test and training separated by time, or at random? | A random split leaks a card's future into training |
| Does the same code compute training and production features? | Two implementations will differ |
| How late do labels arrive, and what does "no label" mean? | A recent payment isn't legitimate, it's undecided |
| What does a blocked customer cost against missed fraud? | Sets the threshold, and thus the useful metric |
| Which features may be used for this decision, legally? | Some attributes are restricted, and decisions must be explainable |

**Requirements I'd write down:** features reproducible for any past payment; online and offline values equal for the same payment; training sets versioned with their cut-off date. **Security:** card numbers are tokenised before they reach this platform.

## Phase 2
Design the data model for training and serving. Then handle this: **a payment labelled legitimate in March's training set becomes a chargeback in April.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_transaction` | one authorisation request | Event time and arrival time |
| `fact_label_event` | one label decision | `known_at`. Append-only, so a payment can have several |
| `feature_value` | one payment and feature-set version | Logged *at scoring time*: the values the model really saw |
| `training_set` | one payment, per cut-off | Built from the above, with cut-off and feature version |

**The complication** is solved by never storing "is_fraud" on the transaction. A label is an event with a time. A training set for cut-off 22 March uses labels with `known_at` up to 22 March; the April set sees the chargeback. Both are reproducible.

Three states, not two: fraud, legitimate (old enough, and no chargeback), and **not yet known**.

## Phase 3
Write the feature "number and amount of payments on this card in the previous 24 hours". Two payments share the same timestamp. Then write the label status for a training cut. Show the leak.

### Answer
**The leak: join a daily aggregate.**

{{sql:23_fraud_features:wrong_daily_aggregate}}

{{table:23_fraud_features:wrong_daily_aggregate}}

T1, the first payment on the card, "knows" there will be four payments worth 590 that day, including the 500 fraud at 23:00. In training this is a brilliant feature. In production it doesn't exist yet.

**Correct: only what happened strictly before.**

{{sql:23_fraud_features:point_in_time_window}}

{{table:23_fraud_features:point_in_time_window}}

- T2 and T3 share a timestamp. Neither sees the other, because at that instant we can't say which came first.
- The frame ends just *before* the current row. A plain `rows` frame would include one tied payment, depending on sort order.
- An equivalent self join gives the same rows and is the independent check in the lab.

**Labels: missing isn't negative.** Training on 22 March as though a missing label meant "legitimate":

{{table:23_fraud_features:wrong_missing_label_is_negative}}

With a 30-day maturity rule:

{{sql:23_fraud_features:label_status}}

{{table:23_fraud_features:label_status}}

On 22 March, five of the six rows aren't usable as negatives. On 5 April, all six are decided and the fraud rate is 2 in 6.

One bias remains: using fraud immediately but legitimate only after 30 days overweights fraud in recent data. Apply the same maturity rule to *both* classes when you train.

## Phase 4
Build the feature step so that training and production can't disagree. How do you prove it?

### Answer
One definition, and one implementation where possible:

{{py:python/cases/rules.py:features}}

The rule takes a card's payments and returns values as of each payment. The offline build runs it over history, and a test compares it with the SQL.

For serving, an online store keeps the recent payments per card and evaluates the same definition. **Proof in production** is a comparison: log the values used at scoring time, recompute them offline the next day, and alert when they differ.

| Where they differ | Usual cause |
|---|---|
| Offline count is higher | Payments that arrived late were in the history but not online |
| Values shifted by hours | Time zones |
| Zero online, not offline | Online store expired or failed, and a default was used |

Late data is subtle. The honest offline value uses *arrival* time as well: what had we received when we scored? If we ignore that, a small leak remains even in correct event-time code.

**Failure behaviour:** if the online store is unavailable, score with a flag "features missing" and a conservative rule. Never pretend that missing means zero.

## Phase 5
The self join on `card_id` with a 24-hour condition is slow. One merchant test card has 4,000 of the 1 million payments. Explain, and choose an alternative.

### Answer
The hash join matches on `card_id` only, and checks the time condition for every pair with the same card. For the test card that's 4,000 × 4,000 = 16 million pairs, against a typical card with about 20 payments and 400 pairs. Cost grows with the *square* of the busiest key.

The window reads each payment once, sorted by card and time, and moves the frame along.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Slowest task, main stage (ms) | Task time (s) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Self join, 24-hour condition | {{CASE-13:1_self_join:median}} | {{CASE-13:1_self_join:dur_max}} | {{CASE-13:1_self_join:task_s}} | {{CASE-13:1_self_join:shuffle_write}} |
| `RANGE` window | {{CASE-13:2_range_window:median}} | {{CASE-13:2_range_window:dur_max}} | {{CASE-13:2_range_window:task_s}} | {{CASE-13:2_range_window:shuffle_write}} |

The join produces {{CASE-13:1_self_join:rows_SortMergeJoin}} rows for a million payments, and then aggregates them back. It also reads and shuffles the table twice. At this size the difference is moderate. It grows with the square of the busiest card, so test with your real maximum and not with the average.

The results are identical. A caution about the window: a frame with a moving *start* can't simply keep a running total for every aggregate, so very large frames per key still cost. If a card has millions of payments in 24 hours, use hourly buckets and accept a coarser window edge.

And a business answer: a test card has no place in training data. Exclude it, and the self join becomes acceptable too.

## Phase 6
Design the monitoring page for the fraud lead. Why isn't the detection rate for yesterday on it?

### Answer
Yesterday's labels don't exist yet. A "detection rate" for yesterday would be near zero or invented.

| Horizon | What can honestly be shown |
|---|---|
| Today | Payments scored, share blocked, score distribution, feature-missing rate, latency |
| This week | Online and offline feature agreement, manual review results |
| 30 days and older | Detection rate and false-positive rate on *mature* labels, by amount and by count |

Every quality metric shows its label maturity. Count and amount are both needed: finding 90% of cases but only 40% of the money is a poor result. The threshold is shown with its cost on both sides.

## Phase 7
On Saturday the share of blocked payments triples. Customers complain. The model hasn't changed. What do you check, and what do you do first?

### Answer
1. **Limit harm first.** Ask the fraud lead to approve a switch to the rule-based fallback, or to send blocks to review. That's their risk decision, and it should be a prepared switch.
2. **Compare inputs, not the model.** Which feature's distribution moved? Look at the feature-missing rate, then at the values for blocked payments.
3. **Likely causes:** a replayed topic, so the 24-hour count includes duplicates; a unit change from dollars to cents; a time-zone or summer-time shift; or a real sales event with unusual but legitimate volume.
4. **Confirm** by recomputing the features offline for a few hundred blocked payments and comparing them with the logged values.
5. **Recover:** deduplicate by payment id, rebuild the affected cards, and re-score blocked payments so that good customers are released.
6. **Prevent:** idempotent updates to the online store, schema checks on amounts, and an alert on each feature's distribution.

And afterwards: exclude or mark that Saturday in future training data, since blocked payments have no natural label.

## Phase 8
Defend it. "Isn't a feature store the answer?" "Why not stream everything?" "Can we use chargebacks from the first week to train faster?"

### Answer
- **A feature store** organises shared definitions and point-in-time joins. It doesn't correct a definition that leaks or a wrong timestamp. With five features and one model I'd begin with a tested library and logged features, and buy when several teams share features.
- **Streaming everything:** only features that need seconds. A card's 90-day average can be computed nightly. Every streaming feature is another state to restore after a failure.
- **Early chargebacks:** the ones that arrive early aren't typical. Training only on them teaches the model early-reported fraud. Use a shorter maturity window only after measuring how much fraud it misses.
- **What I'd do before any rebuild:** retrain the current model without the leaking feature and split by time. If the offline result falls to production level, the cause is proven in a day.

## Cards
- Q: [Diagnosis] A model is excellent offline and poor from day one in production. Drift? | A: Unlikely, since drift develops over time. Suspect leakage or a difference between offline and online features.
- Q: [Trap] What is wrong with joining a daily card total to each payment of that day? | A: Early payments see later ones. At scoring time that information does not exist.
- Q: [Correctness] Two payments share a timestamp. Should each count the other as history? | A: No. The order is unknown, so use strictly earlier events. A RANGE frame that ends before the current value does this; ROWS doesn't.
- Q: [Correctness] A payment has no fraud label. Is it legitimate? | A: Only once it's older than the label maturity period. Before that it is not yet known.
- Q: [Performance] Why is a self join for a 24-hour count dangerous? | A: It compares all pairs with the same card, so cost grows with the square of the busiest card. A window sorts once.
- Q: [Architecture] How do you detect that online and offline features disagree? | A: Log the values used when scoring, recompute them offline, and alert on differences.

## References
- [Spark: window functions](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-select-window.html)
- [Spark: optimizing skew join](https://spark.apache.org/docs/latest/sql-performance-tuning.html#optimizing-skew-join)
