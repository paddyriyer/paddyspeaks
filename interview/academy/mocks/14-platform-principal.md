---
id: MOCK-14
title: "Principal: a data platform for 40 teams"
level: Principal
minutes: 60
summary: No product question. Who owns what, what's central, and how do you say no?
---
## Q: Business requirements and grain
A company with 40 teams wants "a modern data platform". There are three warehouses, a lake, and 2,000 dashboards. You've been there for two weeks. What do you find out before you propose anything?
### Checks
- Asks for decisions that fail today for lack of data
- Measures use: what's really opened
- Costs, incidents and waiting times as a starting point
- Talks to those who left the central team
- Names what must not be changed
### Probe
Which three numbers do you want in the first week?
### Probe answer
How long does a new question take to answer? How many of the 2,000 dashboards were opened in the last 90 days? How much does it cost, by team?
### Hard
The CTO has already promised a product by name. What now?
### Hard answer
I ask which problem it's meant to solve, and take this as the first test case. If it fits, good. If not, I show it with the case and not with an opinion on the product.
### Strong
"I'd speak with ten teams and ask each: 'What was the last thing you couldn't decide?' In parallel, I count use and cost from logs. After two weeks I have three problems with names, and a list of what nobody would miss. I only propose an architecture when I can say which of the three it solves."
### Revise
DE-25, DE-21, CASE-25

## Q: Dimensional modeling and architecture
Central team or data in the hands of the domains? Take a position and tell me which part goes wrong.
### Checks
- Divides: platform and rules central, content with those who know it
- Shared dimensions have one owner
- Names conditions: domains need people for it
- Names the risk of each side
- Starts small and not with all 40
### Probe
Who owns "customer"? Everybody uses it.
### Probe answer
One team, by name, with a right to say no. Usually the one that creates customers. The platform team supports it and doesn't own it, or it becomes a bottleneck again.
### Hard
Six teams have no engineer at all. What becomes of their data?
### Hard answer
For them, a central team does it, openly and as a service with a queue. To demand ownership from people who can't take it only creates abandoned tables.
### Strong
"Content belongs to those who understand it; tools, security, catalogue and shared dimensions are central. What goes wrong is nearly always the middle: customer, product, calendar. So I'd appoint owners for these *first*. I'd begin with three domains that want to do it. If they aren't faster after six months, I've been wrong and it has only cost three."
### Revise
DM-05, DE-19, DE-22

## Q: Data quality and recovery
How do you make 40 teams deliver reliable data, without 40 meetings a week?
### Checks
- Contract per published table: meaning, freshness, owner, notice for changes
- Checks in the pipeline and not in documents
- Few levels: not every table is critical
- Visible reliability per table
- Consequence if a contract isn't met
### Probe
A team changes a column without notice, and the annual accounts fail. Who's to blame?
### Probe answer
The process. The change should have failed in *their* build, because the contract is tested there. I'd build this check, and not write a reminder.
### Hard
A team says: "We don't have time for contracts."
### Hard answer
Then their table isn't marked as reliable, and nobody may build critical reports on it. This is stated openly. Usually time is found when the first important consumer asks.
### Strong
"Three levels. 'Critical' has an owner on call, tests and a guarantee of notice: perhaps 50 tables. 'Reliable' has an owner and tests. 'Free' has nothing and says so. The contract is a file next to the code, and the build checks it. I'd show reliability per table publicly. That works better than any committee."
### Revise
DE-19, DE-20, PY-12

## Q: Execution-plan interpretation and performance
The platform costs 4 million a year (an invented figure), growing by 40%. The CFO wants a cut of 30%. How do you proceed, and what won't you do?
### Checks
- Breaks costs down by user and purpose first
- Finds what nobody uses
- Knows what's typically expensive: idle time, full reloads, too much freshness
- Calculates cost per use
- Protects reliability of critical data
### Probe
Where would you look first?
### Probe answer
Machines that run without work, tables that are rebuilt daily and never read, and jobs that run every 5 minutes for a report opened once a day.
### Hard
You find 20%, not 30%. What do you say?
### Hard answer
Exactly that. Then I offer the next 10% as a choice with a price: which freshness, which history, which service do we give up? That decision belongs to the business and not to me.
### Strong
"In two weeks I have costs by team and use. I expect that about a fifth can go without anybody noticing. I'd do this at once. Then each team sees its costs, monthly. What I won't do is a flat cut of 30%: it would hit the annual accounts as hard as the forgotten experiments."
### Revise
DE-21, CASE-21, DE-24

## Q: Dashboard and communication
The head of a large division tells you: "Your platform is too slow for us. We'll build our own." You have 15 minutes with them. How do you use them?
### Checks
- Listens and asks for the concrete case
- Admits what's true
- Names costs that they haven't seen: security, on-call, shared numbers
- Makes an offer with a date
- Accepts an own solution if it's reasonable
### Probe
They're right: they waited five weeks for a table. What do you offer?
### Probe answer
This table by Friday. And a way in which they can do it themselves in future, with our checks. The second is more important, because otherwise it'll happen again.
### Hard
After the talk they still want to build it. Do you escalate?
### Hard answer
Only if the company would be harmed, for example with customer data without protection. Otherwise I agree on the interfaces: same customer key, contracts for what others use, costs on their budget. In a year we compare.
### Strong
"First: 'Five weeks is too long, you're right.' Then I ask which three things they need first. I say what will come to them in their own solution: rights, nights on call, and one meeting a month on why the numbers differ. And I offer: this table by Friday, and self-service in six weeks. If they still go, then with shared keys. I'd rather have a neighbour than an enemy."
### Revise
DE-13, DM-05, BI-01
