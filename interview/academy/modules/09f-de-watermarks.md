---
id: DE-16
title: Event time and watermarks: which late events are really dropped
area: Distributed data engineering
minutes: 45
visual: de16
labs: spark/de16_watermark.py
evidence: EXECUTED on Spark 4.3.0 Structured Streaming, deterministic input
summary: The watermark moves with the data, not with the clock. An event older than the watermark can still count.
---
## Candidate
Count events per 10-minute window of **event time**. Events may be late. You use Spark Structured Streaming, append mode, and `withWatermark("ts", "10 minutes")`.

Seven small files arrive, one per micro-batch:

| File | Events (event time) |
|---|---|
| 1 | a 10:01, b 10:04 |
| 2 | c 10:12, d 10:03 |
| 3 | e 10:21 |
| 4 | f 10:07, g 10:14 |
| 5 | h 10:35 |
| 6 | i 10:24 |
| 7 | j 11:00 |

Before you look: which events are dropped? When is the window 10:00 to 10:10 sent? Is anything never sent?

## Learn
### Two clocks
**Event time** is when it happened. **Processing time** is when we saw it. A phone that was offline for a day separates them. Windows by processing time are simple, and they count yesterday's events today.

### What a watermark is
A statement about completeness: "I no longer expect events older than this."

`watermark = newest event time seen so far − allowed delay`

It has two jobs: it decides when a window's result is final, and it allows the engine to delete state. Without it, every window stays in memory forever.

- It moves only when newer *events* arrive. If the source is silent, it stands still.
- In Spark, a new value applies from the **next** micro-batch.
- It never goes back.

### Output modes
| Mode | Sends | Fits |
|---|---|---|
| Append | Each window once, when final | Files, tables without updates |
| Update | A window every time it changes | A target with upserts |
| Complete | The whole result every time | Small results only |

## Trap
"Everything older than the watermark is dropped." Look at what happened to `i`:

{{table:DE-16:log}}

`i` happened at 10:24, and the watermark was 10:25. It was older than the watermark, and it was **counted**. For a windowed count, Spark compares the watermark with the *end of the window*. The window 10:20 to 10:30 was still open.

Only `f` was dropped: its window ended at 10:10, and the watermark was 10:11.

`d` is nine minutes older than `c`, arrives in the same file, and counts as well.

## Solution
{{table:DE-16:windows}}

- **10:00:** four events happened, and three were counted. `f` is missing. Nothing failed; only a metric recorded it: `numRowsDroppedByWatermark`.
- **11:00:** never sent. `j` is waiting in state, because no later event has moved the watermark past 11:10. At the end of a day or after a test, the last windows are always missing.

**Choosing the delay.** Measure how late events arrive, for instance the 99th and 99.9th percentile. A longer delay means more complete results, later results and more state. In append mode, a 10-minute window with a 10-minute delay is sent at least 10 minutes after it ends.

**What to do with the dropped ones.** Spark removes them silently, with no side output for a windowed count. So keep the raw events in a table, and correct the affected windows with a daily batch job. Streaming gives a quick answer, and batch the final one, from the *same* definition.

```python
counts = (events.withWatermark("ts", "10 minutes")
          .groupBy(F.window("ts", "10 minutes")).count())
```

`withWatermark` must be on the same column as the window, and before the aggregation.

### 60–90 second answer
"The watermark is the newest event time minus ten minutes, applied from the next batch. After file three it's 10:11. So f at 10:07 is dropped, because its window ended at 10:10. g at 10:14 counts. i at 10:24 also counts, even though the watermark is already 10:25, since the test is the end of the window. Each window is sent once, after the watermark passes its end. The last one, at 11:00, isn't sent until newer events arrive. I'd choose the delay from measured lateness, alert on dropped rows, and correct the final numbers in batch from the raw events."

## Followups
1. Q: One device has a wrong clock and sends an event from next year.
   A: The watermark jumps a year ahead, all windows close, and every normal event after that is dropped. Validate event time before `withWatermark`: reject anything more than a few minutes in the future, and quarantine it.
2. Q: One of 20 Kafka partitions is silent. What happens to the watermark?
   A: In Spark it's based on the newest event over all input, so the active partitions move it, and the slow partition's events may be dropped when they come. Flink takes the minimum over partitions, so one silent partition holds everything back unless you configure idleness. Same word, different behaviour.
3. Q: You join two streams, clicks and purchases. Why do both need a watermark?
   A: To know how long to keep unmatched rows on each side. You also need a time condition, such as a purchase within one hour of the click. Without both, the state grows without a limit.
4. Q: The job was stopped for six hours. Are events lost on restart?
   A: Not because of the pause itself, since the watermark follows events and not the clock. But a large first batch mixes six hours, and its newest event sets the next watermark. Limit the batch size and read in order. And check that the source's retention is longer than the outage.
5. Q: Can you change the delay from 10 to 30 minutes on a running query?
   A: You can restart from the same checkpoint with a new delay, but windows already closed don't reopen. Changing the grouping or the state's schema isn't allowed. Then you need a new checkpoint, and a plan for the overlap.
6. Q: Is the result exactly once?
   A: State and offsets are consistent through the checkpoint. End to end it depends on the target: `foreachBatch` can run twice for one batch after a failure. Use the batch id or the window as key, and write idempotently.

## Cards
- Q: [Definition] How is Spark's watermark calculated? | A: Newest event time seen minus the allowed delay. It applies from the next micro-batch and never goes back.
- Q: [Trap] An event is older than the watermark. Is it always dropped from a windowed count? | A: No. It counts if its window ends after the watermark.
- Q: [Scenario] Watermark 10:11, event 10:07, 10-minute windows. Counted? | A: No. Its window ended at 10:10, before the watermark.
- Q: [Diagnosis] A stream test never outputs its last window. Why? | A: No later event moves the watermark past the window's end. Send one more, newer event.
- Q: [Recovery] A device sends an event dated next year. Effect? | A: The watermark jumps, and normal events are dropped as late. Reject future timestamps before the watermark.
- Q: [Trade-off] What does a longer allowed delay cost? | A: Later final results in append mode, and more state. It gains completeness.
- Q: [Diagnosis] Which metric shows silently lost late events? | A: numRowsDroppedByWatermark in the query progress. Alert on it.
- Q: [Definition] What two things does a watermark make possible? | A: Declaring a window final, and deleting its state.
- Q: [Architecture] How do you get final numbers if late events are dropped? | A: Keep the raw events and recompute the affected windows in batch, with the same definition.
- Q: [Correctness] Is foreachBatch exactly once? | A: Not alone. A batch may be repeated after a failure. Make the write idempotent with the batch id or window key.

## References
- [Spark: handling late data and watermarking](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html)
- [Flink: event time and watermarks](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/time/)
