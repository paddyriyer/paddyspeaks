---
id: MOCK-22
title: "Principal: turn off the old warehouse"
level: Principal
minutes: 60
summary: 1,000 jobs, a contract that ends, and a predecessor who failed. (All figures are invented.)
---
## Q: Business requirements and grain
You inherit a migration that's been running for two years: 70% of the tables have been copied, not one report switched over. The contract for the old system ends in 14 months. Your first three weeks?
### Checks
- Defines progress as "old thing turned off"
- Finds out which reports are used
- Examines why nothing has been switched
- Chooses one complete area as a test
- Prepares a plan B for the contract
### Probe
Why has nothing been switched, do you think?
### Probe answer
Because nobody could prove that the new numbers are right, or because nobody from the business was responsible for saying so. Rarely because of technology.
### Hard
After three weeks you believe that 14 months isn't enough. When do you say it?
### Hard answer
Now, with the calculation and three options: reduce the scope, extend the contract for part of it, or more people, with the effect of each. In ten months only the most expensive of them is left.
### Strong
"70% copied and 0 switched means that we have two systems and double costs. I'd stop copying. I take one area, bring it to the end in ten weeks, including turning off the old one. This gives me a real speed. In parallel, I count what's used. I expect that a third isn't needed, and that saves more time than anything else."
### Revise
CASE-25, DE-13, DE-21

## Q: Dimensional modeling and architecture
In the old system there's a table with 340 columns that everybody uses. Do you copy it or model it anew?
### Checks
- Separates "same result" from "better model"
- First compatible, so that users can switch
- Behind it a clean model
- Finds out which columns are used
- Names an end date for the compatible view
### Probe
Of 340 columns, 90 are used. What do you do with the other 250?
### Probe answer
Leave them out, with an announcement and a list. If somebody needs one, it can be added in a day. To test 250 columns that nobody reads would be weeks.
### Hard
Two of the 90 are calculated wrongly in the old system. Copy the error?
### Hard answer
First yes, so that the comparison comes to 0. Then correct it as a separate, announced step, with the old column beside the new one for a time. If you do both at once, you can't explain any difference.
### Strong
"Both. The new model is a star with clean definitions. On top there's a view with the 90 old names, so that reports can switch without being rewritten. It has an end date and a counter for its use. That separates moving from improving. The team can prove the first and argue about the second."
### Revise
DM-16, CASE-25, DM-15

## Q: Data quality and recovery
How do you prove that the new system is right? The users say: "We'll have a look at it."
### Checks
- Automatic comparison by key, not by eye
- Classes for explained differences, approved by the business
- Several weeks in parallel, including a month end
- A criterion for switching, fixed before
- Says that equal to the old one doesn't mean right
### Probe
They looked, and said "looks good". What's that worth?
### Probe answer
Little. People check the numbers they know and only totals. In our lab, two tables had the same total and three wrong rows.
### Hard
After four weeks, 0.02% of the rows are still unexplained. Do you switch?
### Hard answer
It depends on *which* ones. If they're spread, small, and the business signs for it: yes, with a list. If all of them are from one contract type, that's an error with a small share, and no.
### Strong
"Every night, all critical tables are compared by key, and each difference gets a class: rounding, time zone, empty text, corrected error, *unexplained*. The rule was fixed beforehand: 0 unexplained for ten days, among them a month end. Then the owner in the business signs. 'Looks good' isn't part of it."
### Revise
CASE-25, SQL-24, SQL-23

## Q: Execution-plan interpretation and performance
A job that took 20 minutes in the old system takes 3 hours in the new one. The team says: "The new system is slow." How do you go about it?
### Checks
- Reads the plan before judging
- Knows typical causes: row-by-row functions, many small updates, loops
- Rewrites the approach and not only the syntax
- Checks whether results are the same
- Doesn't start with a larger cluster
### Probe
You find a loop with 30,000 single updates. Why was that fast in the old one?
### Probe answer
The old database was made for changing single rows, with indexes. In the new one, each update writes files and a new version. 30,000 versions, and each reads the ones before. The same logic as *one* join is quick.
### Hard
The author says: "Then I'll copy the loop to Python and use 50 threads."
### Hard answer
Then 50 writers compete for the same table, with conflicts. The problem is the row-by-row approach. I'd sit down with them and write the set-based version together. It's usually shorter.
### Strong
"I take the plan and the number of commands. In most cases, it's code that was translated line by line: a function for each row, a loop with updates, a cursor. In our lab, the same small function took {{CASE-25:1_function_copied_as_python:median}} seconds as Python and {{CASE-25:2_written_as_sql:median}} as SQL. I rewrite the ten most expensive ones, with the old output as the test."
### Revise
CASE-25, PY-23, SQL-18

## Q: Dashboard and communication
The team that has run the old system for 15 years is against you. Without them you'll fail. What do you do, and what do you say in the first meeting?
### Checks
- Understands the fear: their knowledge becomes worthless
- Asks for their knowledge and uses it visibly
- Gives them a clear role in the new system
- Honest about what ends
- Doesn't promise what they can't keep
### Probe
The most experienced person says in front of everyone: "This will never work."
### Probe answer
"You've seen two attempts fail. What was the reason?" And I write it down. It's probably the best list of risks I'll get. Then I ask which of them they'd solve first.
### Hard
One of them quits in month four, with half of the knowledge.
### Hard answer
That was a known risk, so knowledge should be distributed from week one: in pairs, with the rules as tests and not in heads. I'd ask for four weeks of transition and extra pay for it. And I'd ask myself what I overlooked.
### Strong
"'You've kept this alive for 15 years, and the company earned money with it every day. The system ends, and your knowledge doesn't. I need you for two things: to say what's right, and to help build the new one, with training from this month on. I can't promise that everything stays the same. I promise that you'll hear it from me first.' And then I keep to it."
### Revise
CASE-25, DE-20
