---
id: DE-20
title: Observability and incidents: alarms that find something
area: Distributed data engineering
minutes: 50
visual: de20
labs: python/topics/observe.py, python/tests/test_topics_3.py
evidence: EXECUTED on Python 3.13 with synthetic data, tests run in CI on 3.12
summary: Three alarms watch the same table for twelve weeks with five incidents. Then the CFO calls, and the first ten minutes count.
---
## Candidate
**Part 1.** A table gets about 100,000 rows on a weekday, half as many on Saturday, and even fewer on Sunday. The number grows slowly. The current alarm goes off below 50,000 rows. It rings on most Sundays, and nobody looks any more. Last month it missed a day on which half of the files were missing.

Design a better alarm.

**Part 2.** Monday, 8:40. The CFO says: "Yesterday's revenue on the dashboard is far too low, and I have a board meeting at 10." You're on call. What do you do in the first ten minutes?

## Learn
### Five things to watch
| Signal | Question |
|---|---|
| Freshness | When was the last complete load? |
| Volume | As many rows as usual? |
| Distribution | Do values and shares look as usual? |
| Schema | Did columns or types change? |
| Lineage | What comes before this table, and what after? |

A *monitoring* system answers questions you asked in advance. *Observability* means that you can also answer new ones, because the signals are recorded.

### Two ways an alarm can fail
- **Missed:** something was broken, and it was silent.
- **False alarm:** nothing was wrong, and it rang.

False alarms cause missed ones, since people stop looking.

## Trap
"More than three standard deviations from the average, that's statistics."

{{table:DE-20:incidents}}

The average contains weekdays and Sundays, so the normal spread is huge. Half of a Tuesday's data lies inside it. So is a Friday that's a quarter too low. Only a total failure and a double load stand out. And after one bad day, that day makes the spread even larger.

## Solution
### Part 1: compare Tuesday with Tuesdays
{{py:python/topics/observe.py:same_weekday}}

{{table:DE-20:alarms}}

- **Same weekday:** Sundays no longer ring.
- **Median, not average:** one old incident doesn't move it.
- **Both directions:** too much is an error too.

Don't expect zero false alarms in real life: this is synthetic data without holidays or campaigns. The limit of 18% is a choice: smaller finds more and rings more often. Public holidays need a calendar.

### Part 2: the first ten minutes
1. **Tell people (2 minutes).** "We see it, we're looking into it, next message at 9:00." Put a note on the dashboard. Someone may be using the number right now.
2. **Find out how far it goes (3 minutes).** Is it one day, one region, one report? When was it last right?
3. **Go upstream, not into the code.** Which tables are broken, and which of those has only healthy tables before it? Start there.
4. **Limit the damage.** Stop exports and jobs that depend on it. Set the dashboard back to the last good version.
5. **Give the CFO something usable by 9:30:** the last correct number with its date, or the total directly from the source system, clearly marked.

Only then repair it, by running the affected days again (DE-18), and check with the source before you say that it's fixed.

What a broken table reaches, from the lineage:

{{table:DE-20:reach}}

The fraud model is on that list. Nobody had called about it.

### Afterwards
Write down what happened, how long it took to **notice** it and how long to **fix** it, and which check would have found it. No names. One or two actions, each with an owner and a date.

### 60–90 second answer
"A fixed limit can't work with a weekly pattern, and an average with standard deviations is too wide for the same reason. I'd compare each day with the median of the last six same weekdays, in both directions. In our simulation that found all five incidents, where the other two alarms found two each. For the CFO: first I'd say that we know, and when they'll hear more. Then how far it goes: which days, which reports. I'd go upstream along the lineage to the first broken table. I'd stop exports, and put the dashboard back to the last good version. Before the meeting they'd get the last correct number or the figure from the source, marked as such. After that comes the repair, a check against the source, and a short review of why we didn't notice it ourselves."

## Followups
1. Q: 400 tables. Do you put this alarm on each?
   A: No. I'd rank them by what depends on them, using the lineage. Freshness and volume on the 30 that matter, with an owner for each. For the rest, collect the signals and don't ring. When an incident comes, the history is there.
2. Q: Which alarm do you want if you may have only one?
   A: Freshness of the final table that people use. If anything before it fails or hangs, it becomes stale. It doesn't find wrong values, but it finds the most frequent cause: something didn't run.
3. Q: How do you measure if you're getting better?
   A: Time until we notice, time until it's fixed, and the share of incidents that *we* found before a user did. The number of incidents alone is misleading, since better alarms find more.
4. Q: The root cause is a change by another team. How do you write that?
   A: As a gap in the system: "A unit could change without a check noticing it." The other team takes part in the review. The action is a contract test in their build. "Team X must be careful" isn't an action.
5. Q: Should you fix the data first or find the cause first?
   A: Stop the damage first, then find the cause as far as needed so that the fix isn't undone by the next run. If I reload yesterday and the bug is still there, I get the same wrong number. The complete explanation can wait until the afternoon.
6. Q: An alarm rings each night at 3, and goes away by itself. What do you do?
   A: Either it's not an alarm, and I delete it or give it more time. Or it's a sign of something that will fail properly one day, and then it gets a ticket with an owner. Leaving it as it is isn't an option, because it teaches people to ignore alarms.

## Cards
- Q: [Concept] Name the five signals of data observability. | A: Freshness, volume, distribution, schema and lineage.
- Q: [Trap] Why does "three standard deviations" miss half a Tuesday? | A: Weekdays and weekends are mixed, so the normal spread is huge.
- Q: [Technique] Which comparison suits data with a weekly pattern? | A: The median of the last same weekdays.
- Q: [Technique] Why the median and not the average? | A: One earlier incident doesn't move it.
- Q: [Incident] First step when an executive reports a wrong number? | A: Say that you know, and when the next message comes. Mark the dashboard.
- Q: [Incident] Where do you start looking? | A: At the first broken table that has only healthy tables before it.
- Q: [Incident] What do you do before you repair anything? | A: Limit the damage: stop exports, go back to the last good version.
- Q: [Decision] You may have one alarm. Which one? | A: Freshness of the table that people use.
- Q: [Metric] Which numbers show that incident handling improves? | A: Time to notice, time to fix, and how often you noticed before the users.
- Q: [Culture] What belongs in a review after an incident? | A: What happened, which check was missing, and one or two actions with an owner. No blame.

## References
- [Google SRE book: monitoring distributed systems](https://sre.google/sre-book/monitoring-distributed-systems/)
- [Google SRE book: postmortem culture](https://sre.google/sre-book/postmortem-culture/)
- [OpenLineage: documentation](https://openlineage.io/docs/)
