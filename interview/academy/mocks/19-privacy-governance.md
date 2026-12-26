---
id: MOCK-19
title: "Privacy and governance: may we use this?"
level: Staff
minutes: 50
summary: Deletion, pseudonyms, access and a request from marketing that sounds harmless.
---
## Q: Business requirements and grain
Marketing wants to "use all customer data for better recommendations", including support chats. What do you ask before you talk about tables?
### Checks
- Purpose and legal basis
- Which data is needed for it, and which isn't
- What people were told when they gave the data
- Who sees it, for how long
- Involves data protection early
### Probe
"But we already have the data." Isn't that enough?
### Probe answer
No. It was collected for another purpose: to help with a problem. A new purpose needs its own basis. And customers would hardly expect it.
### Hard
They only want to use *topics* from the chats, not the text. Is it all right then?
### Hard answer
Better, but not automatically. "Asked about cancelling" or "mentioned illness" is still personal, possibly sensitive. Have it checked, exclude certain topics, and test whether it helps at all.
### Strong
"I'd ask which recommendation gets better with it. Usually purchases and clicks are enough, and then the chats don't need to be touched. If they're really needed: data protection first, then a pilot with aggregated topics, a period of 90 days, and no access to the text for people. The least data that serves the purpose is also the least to protect."
### Revise
DE-22, CASE-07

## Q: Dimensional modeling and architecture
A person asks for deletion. Their data is in the raw layer, in 60 tables, in a feature store, in exports and in a machine learning model. Design it so that it takes days and not months.
### Checks
- Personal data in few places, facts with a random key
- A register of all locations
- Deletion as an event that each system confirms
- Backups and exports considered
- Facts may stay if they can no longer be linked
### Probe
You delete the row that links name and key. Are the 60 tables anonymous now?
### Probe answer
Perhaps not. Free text, rare combinations or an exact location can still identify a person. The more precise the facts, the more has to go or be made coarser.
### Hard
And the trained model?
### Hard answer
As a rule, a single person can't be taken out. Train again regularly without the deleted data, and check that it can't reproduce individual records. How strict this has to be is for the lawyers.
### Strong
"One table links the person and a random key. All others only know the key. Deletion removes this link, and personal fields in the few places where they're kept. Each system confirms with a date, and a job looks for keys that should be gone. Exports have an owner and an expiry date. That's worth more than any later clean-up."
### Revise
DE-22, DE-11, PY-13

## Q: Advanced SQL correctness
A colleague shares a table "without personal data": postcode, date of birth, sex, diagnosis. They've hashed the insurance number. Check it.
### Checks
- The combination identifies many people
- A hash of a short number can be tried out
- Counts how many rows are in groups below a limit
- Coarser values: age groups, two-digit postcode
- Random keys and not hashes
### Probe
How do you show it to the colleague within a minute?
### Probe answer
Count the rows whose combination of postcode, birth date and sex occurs only once. It's often the majority. Then ask how many people know one of these three about a neighbour.
### Hard
They add a secret salt to the hash. Safe now?
### Hard answer
Better, as long as the salt stays secret. But the same person has the same hash in all tables, so they can be linked. And the three other columns are still there.
### Strong
"`select count(*) from (select … count(*) over (partition by postcode, birth_date, sex) n) where n < 5`. If the result isn't 0, it isn't anonymous. I'd replace the date with ten-year groups, shorten the postcode, use a random number per project, and count again. And the table stays under access control anyway."
### Revise
CASE-07, DE-22, SQL-04

## Q: Data quality and recovery
Access rights: 300 people can read everything, "because it's always been like that". How do you change this without stopping work?
### Checks
- Measures who really reads what
- Starts with the most sensitive
- Roles by task and not per person
- Quick way to request, with an expiry
- Announces it, and watches after the change
### Probe
From the log, 240 people have never opened the sensitive table. What do you do on Monday?
### Probe answer
Take their right away, with an announcement. Nobody will notice. That's 80% less risk in one day. The other 60 are asked what they need it for.
### Hard
The head of a team demands full access "in case".
### Hard answer
Friendly, but no. "In case" is what the quick request is for: an hour in working time, limited to 30 days, with a reason. If this works well, nobody needs a stock of rights.
### Strong
"From the log I know who uses what. I begin with ten sensitive tables, and take away what's been unused for 90 days. For the rest, there are roles: 'support reads contact data', 'analysis reads keys without names'. Rights expire. And each quarter, owners get a list of who reads their data. It must be easier to do it right than to go around it."
### Revise
DE-22, PY-13, DM-15

## Q: Dashboard and communication
You notice that a dashboard which has been online for a month shows individual employees' sick days to all managers. It's Friday, 16:00. What do you do?
### Checks
- Takes it offline immediately
- Informs data protection the same day
- Secures logs: who saw it
- Doesn't hide it and doesn't judge alone whether it must be reported
- Looks for similar cases
### Probe
Your manager says: "Let's do it on Monday, nobody has complained."
### Probe answer
The dashboard goes offline now; that's one click. And the deadline for reporting may already be running, because we know about it. I'd call data protection now and tell my manager so.
### Hard
You built it yourself. Does that change anything?
### Hard answer
Nothing about the steps. I'd say it right away, because it'll come out, and because it helps the search. Whoever is punished for reporting reports nothing next time.
### Strong
"16:00 offline. 16:05 call to data protection, with what I know: which data, since when, who had access. I save the access log before it's overwritten. Then I check other dashboards from the same source. I leave open whether it's a case that has to be reported. That isn't my decision, but providing the facts is."
### Revise
DE-22, CASE-07, CASE-23
