---
id: MOCK-05
title: "Principal: the number was wrong for six weeks"
level: Principal
minutes: 50
summary: Incident command, evidence, difficult people and a design you must defend.
---
## Q: Data quality and recovery
08:10. The CFO's office calls: quarterly revenue in the dashboard is 6% above the general ledger. The earnings call is tomorrow. The on-call engineer has already begun "fixing" the table. Your first fifteen minutes?
### Checks
- Stopped changes to the table and preserved its current state
- Put a visible warning on the number, or withdrew it
- Told the CFO's office what is known, unknown, and when the next update comes
- Assigned roles: one leads, one investigates, one communicates
- Didn't speculate about the cause
### Probe
The engineer says, "I've almost got it, five more minutes." What do you do?
### Probe answer
Stop politely and firmly. An unrecorded change destroys evidence and may create a second error. Write down what was changed so far, take a copy, and continue with two people.
### Hard
The CFO asks, "Is the ledger right or are you?" You don't know yet.
### Hard answer
"For the earnings call, use the ledger: it's audited and controlled. We're finding out why ours differs, and I'll tell you by 11 whether anything suggests that the ledger is affected." Give a usable decision without claiming a cause.
### Strong
"First, nobody changes the table; we take a snapshot. The dashboard gets a banner. I tell the CFO's office: we have a 6% difference, use the ledger for tomorrow, next update at 9:00. Then I assign one person to investigate and one to keep a log, and I handle communication. The cause comes later. In the first fifteen minutes the goal is to stop decisions being made on a wrong number."
### Revise
SQL-24, BI-01

## Q: Advanced SQL correctness
Investigate. You have `dashboard_sales(order_id, line_id, amount, load_id)` and `ledger_entry(entry_id, order_id, amount, posted_on)`. What's your first query, and what would each possible result tell you?
### Checks
- Compared at key level with a full outer join, after aggregating both sides
- Classified: only in dashboard, only in ledger, different amount
- Checked duplicates: rows against distinct line ids, per load id
- Measured each class by amount, so the 6% is explained completely
- Considered timing and definition differences, such as tax or posting date
### Probe
Most of the difference comes from orders with exactly double the amount. What do you test next?
### Probe answer
Group by load id. If the same line appears under two loads, a rerun appended. If it's twice in one load, a join multiplies: look for a second match in a dimension or in shipments.
### Hard
The explained differences add up to 5.4%, not 6%. Can you announce the cause?
### Hard answer
Announce it as partial. The remaining 0.6% may be a second, unrelated fault. Say what's explained, how much isn't, and keep the incident open until the remainder is explained or judged immaterial by Finance.
### Strong
"Aggregate both sides to the order, full outer join, and put every order in one class: missing left, missing right, amount differs, equal. Then sum the difference per class; those sums must add up to 6%. Next to it, rows against distinct lines per load, to find a duplicate load. Equal totals wouldn't satisfy me either, because errors can cancel out."
### Revise
SQL-24, SQL-03

## Q: Execution-plan interpretation and performance
Cause found: six weeks ago someone changed a join to `broadcast` "for performance", and at the same time removed a filter on the current dimension version. The author insists that the broadcast caused it. Who's right?
### Checks
- Said that a broadcast doesn't change which rows match
- Named the removed filter as the cause: a customer matches several versions
- Would prove it by testing the two changes separately
- Pointed to the rows out of the join node as evidence that was available all along
- Kept the discussion on the change and not on the person
### Probe
Which metric in the query's own plan would have shown this on the first day?
### Probe answer
Output rows of the join node, compared with its input. A dimension lookup must not increase the number of fact rows.
### Hard
Is there any case in which changing the join strategy does change results?
### Hard answer
The set of rows is the same, but the order isn't guaranteed. If later logic depends on order, such as `first()`, `dropDuplicates` or `row_number` with ties, results can change. The defect is the nondeterministic logic, which the new strategy only reveals. An engine bug is possible too, but would need evidence.
### Strong
"The strategy decides how matching rows are found, not which ones match. Removing the filter lets a customer match each of their historical versions, so lines multiply. We can settle it in ten minutes: restore the filter and keep the broadcast, then the reverse, and compare row counts. The lesson for the review is that two changes went out together, with a check on speed and none on the total."
### Revise
SP-04, DE-05

## Q: Dimensional modeling and architecture
The board asks for a guarantee that this can't happen again. What do you promise, and what do you build?
### Checks
- Refused an absolute guarantee, and offered a measurable one
- A blocking reconciliation with the ledger before publication
- A uniqueness or row-count check at the declared grain
- An owner for the metric and its definition
- Asked why it took six weeks to notice, not only why it occurred
### Probe
Teams complain that blocking checks delay the morning report. Your answer?
### Probe answer
Agree in advance which checks block and which warn. Money and grain block. While blocked, show yesterday's figure with its date. The delay is a decision by the metric's owner and not by the pipeline.
### Hard
A check blocks on the morning of the next earnings call and it's a false alarm. What have you prepared?
### Hard answer
A documented override: the metric's owner may release it with a name, a reason and a time limit, and it's visible on the dashboard. Without that, someone switches the check off for ever.
### Strong
"I can't promise that no error will occur. I can promise that a revenue number which differs from the ledger by more than an agreed tolerance won't be published, and that we'd know the same morning, not after six weeks. For that I need three things: a daily reconciliation that blocks, a check that joins never increase fact rows, and one named owner of revenue. I'd report detection time to you every quarter."
### Revise
SQL-24, DM-01

## Q: Dashboard and communication
Last question. A director who used the wrong number in a public talk is angry with your team, in front of others. Answer them, then tell me what you'd do afterwards.
### Checks
- Acknowledged the consequence without excuses
- Stated plainly what was wrong, and since when
- Didn't blame a person or another team
- Offered something concrete: the corrected figure and help with a correction
- Followed up in private, and closed the loop in writing
### Probe
They say, "I'll never trust your data again." Do you answer with facts or with something else?
### Probe answer
First accept that it's a reasonable reaction. Then offer a small, verifiable step: "Before your next talk, I'll check the figures with you personally." Trust returns through kept promises, not through an explanation of the join.
### Hard
Your own manager wants the report to say "human error". Do you sign it?
### Hard answer
No. It isn't false, but it prevents learning. I'd write that a change to a revenue calculation could reach production without any check on the total, and that this was a gap in our system, for which I'm responsible. I'd explain privately why this protects the company better.
### Strong
"You're right to be angry. The figure you used was 6% too high, it had been wrong for six weeks, and we should have found it. The corrected number is in your inbox, and I'll help with a correction today if you want one. Afterwards I'd visit them alone, listen, and send a short written summary: what happened, what's changed, and how they can see for themselves that a number has been reconciled."
### Revise
BI-01
