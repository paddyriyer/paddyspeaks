---
id: MOCK-03
title: Production Python and recovery
level: Senior
minutes: 45
summary: Retries, checkpoints, late data and tests. The interviewer kills your process at every line.
---
## Q: Python and pipeline engineering
You load orders from a partner's paged API every ten minutes. It sometimes returns 429, 500 and 401, and sometimes hangs. Describe the retry policy, status by status.
### Checks
- A timeout on every request
- Retries for 429, 5xx and network errors, with backoff and jitter
- Honours Retry-After
- No blind retry on 401 or other 4xx errors
- A limit on attempts *and* on total time
### Probe
Why add randomness to the wait?
### Probe answer
Clients that failed together would otherwise return together and overload the service again. Jitter spreads them out.
### Hard
A POST times out. May you retry it?
### Hard answer
Not blindly. The server may have done the work and lost only the reply. Send an idempotency key that the server honours, or check whether the result exists first.
### Strong
"Every call has a timeout. 429 and 5xx are retried with exponential backoff and full jitter, and never before Retry-After. A 401 gets one token refresh and then stops, because repeating a bad credential can lock the account. Other 4xx errors mean my request is wrong. There's a maximum number of attempts and a deadline for the whole run, so a slow partner can't push this job into the next one."
### Revise
PY-11, PY-17

## Q: Data quality and recovery
You write a batch to the target and then save the checkpoint. I kill the process between the two. What happens on restart? Now swap the order.
### Checks
- Data first: the batch is repeated on restart
- Checkpoint first: the batch is lost
- Concluded that duplicates can be repaired and losses can't
- Requires an idempotent write
- Mentioned one transaction for both, where the target allows it
### Probe
What makes your write idempotent, concretely?
### Probe answer
A stable business key, one row per key in the batch, and a version guard, so that a repeated or older record changes nothing.
### Hard
The target is a table on object storage and the checkpoint is a separate file. Can you make them atomic?
### Hard answer
Not across two systems. Store the batch id inside the target's own commit, such as in table properties or a column, and derive the position from the target on restart. Or accept the replay and rely on idempotence.
### Strong
"Data first, then checkpoint: a crash repeats the batch, and an idempotent write makes that harmless. The other order skips a batch and nobody notices. If both live in one database, I put them in one transaction and the problem disappears. If they don't, I save the batch id with the data itself."
### Revise
PY-18

## Q: Python and pipeline engineering
A daily job computes a value per customer from that customer's events. Events arrive up to a week late, sometimes twice, sometimes corrected. Design the incremental step. Avoid rebuilding all customers.
### Checks
- Stored events by a stable id with a version
- Collected the keys affected by the batch, including the old key of a moved event
- Recomputed only those keys from their complete facts
- Committed facts, output and batch marker together
- Kept the business rule as a pure, testable function
### Probe
An event moves from customer A to customer B through a correction. What do most implementations forget?
### Probe answer
To rebuild A. Only B is in the new record, so A keeps a value that includes an event it no longer has.
### Hard
One customer has 80 million events. What changes?
### Hard answer
A full rebuild of that key is too expensive. Save intermediate states at closed boundaries, such as month end, and rebuild from the last one before the earliest affected event. For sums, apply differences, with a regular full rebuild as a check.
### Strong
"I treat every late, repeated or corrected record the same way: it marks a key as needing a rebuild. Facts are upserted by id and version, the affected keys are collected, including the previous key, and the rule runs over that key's facts. Facts, output and batch id commit together. The rule is a pure function, so I can test it with random orders and compare the result with one clean load."
### Revise
CASE-02, CASE-05, PY-18

## Q: Python and pipeline engineering
How do you test that pipeline? I don't want to hear "80% coverage".
### Checks
- Property: any order and any batching gives the same result
- Replay of the same batch changes nothing
- A crash injected at each critical point, then a restart
- An independent implementation or hand-computed expected values
- Clock, network and randomness injected, so tests are fast and repeatable
### Probe
Your test uses the same function to create the expected value. What does it prove?
### Probe answer
Only that the function agrees with itself. Expected values must come from somewhere else: calculated by hand, or by a separate implementation such as SQL.
### Hard
Which failures will these tests never find?
### Hard answer
Wrong assumptions about the source: fields that change meaning, real volumes, concurrent writers and permissions. Those need contract tests, a run against a production-like copy, and monitoring after release.
### Strong
"I test guarantees. Shuffle and re-batch the input a few dozen times: the output must equal one clean load. Repeat a batch: nothing changes. Raise an exception before the commit: nothing was written, and the restart succeeds. Expected values come from SQL or from paper, not from the same code. Time and network are injected, so the suite takes seconds."
### Revise
PY-11, PY-18

## Q: Data quality and recovery
3% of today's records failed validation. Yesterday it was 0.1%. The pipeline can publish the other 97%. Do you?
### Checks
- Refused a yes or no without knowing which records failed
- Grouped failures by reason and by source
- Compared the affected *value*, not only the count
- Named a threshold agreed in advance, with an owner
- Kept the raw record, so that a fix can be replayed
### Probe
The 3% all come from one country. Now?
### Probe answer
Publishing makes that country look as though it collapsed. Hold that country and mark it incomplete, or hold all if totals are shown without the split.
### Hard
The threshold is 5%, so the job published automatically. Whose mistake is it?
### Hard answer
The rule's. A single percentage hides concentration. Use thresholds per source and by value, and compare with the usual level: thirty times normal should stop the job even below 5%.
### Strong
"It depends on which 3%. I'd group by reason and source first. If they're spread evenly and small in value, I'd publish with a visible note. If they're one region or one product, publishing creates a false signal, so I'd hold that part. The raw records are in quarantine, so after the fix I replay them. A jump from 0.1% to 3% should have stopped the job by itself."
### Revise
PY-11, SQL-24
