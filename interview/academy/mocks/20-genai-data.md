---
id: MOCK-20
title: "Data for generative AI: the assistant that quotes old prices"
level: Staff
minutes: 50
summary: Documents, rights, evaluation and cost. You'll be asked how you know that it works.
---
## Q: Business requirements and grain
A company wants an assistant that answers customers' questions about its 80,000 products. What do you clarify before anyone chooses a model?
### Checks
- Which questions, with real examples
- What a wrong answer costs, for example a wrong price
- Which source is the truth for prices and stock
- What it should do if it doesn't know
- How success is measured
### Probe
"Which questions?" They say: "All of them." What now?
### Probe answer
Take 200 real questions from support and sort them. Often a third is "where's my order?", and that's a database query and not a document search.
### Hard
Should the assistant state prices at all?
### Hard answer
If so, never from documents. The price comes from the system at the moment of the question, by a function call. The model only phrases it. A price in an old PDF would otherwise become an offer.
### Strong
"I'd start with 200 real questions, sorted into three groups: facts from a system (price, stock, order), explanations from documents, and questions that belong to a person. Only the second group is a search. For each, I agree on the right answer. That's the test, and it exists before the first line of code."
### Revise
DE-23, CASE-24

## Q: Dimensional modeling and architecture
Design the table of text passages. Documents change each week, exist in three languages, and some are only for dealers.
### Checks
- Passage with document, version, language, validity and access group
- A fixed id from document and position
- Changed documents replace all their old passages
- Version of the embedding model stored
- Rights are filtered during the search
### Probe
Document 7 is shortened from ten passages to six. What happens to the other four?
### Probe answer
If you only write the new ones, four old passages remain and are still found. So replace by document: delete all of the old version and insert the new ones, in one step.
### Hard
Why not filter rights *after* the search?
### Hard answer
If the ten best hits are all for dealers, nothing remains for a customer, although suitable ones exist further down. And every step after the search has already seen secret text. So filter in the search.
### Strong
"One row per passage, with document id, version, position, language, from–to, group and a hash of the text. If the hash is unchanged, I don't calculate the embedding again. An update replaces a document completely. The search always has two filters: valid today and permitted for this user. The version of the embedding model is a column, because two versions must never be mixed."
### Revise
DE-23, CASE-24, PY-18

## Q: Data quality and recovery
The test says "82% correct". After your change it's 84%. May you say that it got better? The test has 150 questions.
### Checks
- 3 questions of difference are within chance
- Same questions with both versions, compared in pairs
- Repeats, because answers vary
- Looks at what got worse
- A larger or more targeted test set
### Probe
How would you compare it better with the same 150 questions?
### Probe answer
In pairs: how many went from wrong to right, and how many the other way? 12 better and 9 worse is nothing. 4 better and 0 worse would be more convincing than the total suggests.
### Hard
Who decides what's "correct" for 2,000 answers a week?
### Hard answer
A second model as a judge, whose agreement with people was measured on a sample of 200. And people for the cases in which it's unsure. Without this check, the judge is just another opinion.
### Strong
"I wouldn't say so. 84 instead of 82% is three questions. I look at the pairs, run each question three times, and read all that changed. If five questions on returns are now wrong, that's more important than the average. And I'd say: 'No proven difference, but duration has halved, so let's take it.'"
### Revise
CASE-24, SQL-09, DE-23

## Q: Python and pipeline engineering
The job that turns 5 million passages into vectors uses a paid interface with a limit on requests. It crashes after 3 million. What have you prepared?
### Checks
- Results are saved in blocks and not at the end
- Restart only does what's missing, by key and hash
- Limit on parallel requests, and waiting with 429
- Costs estimated beforehand
- Version of the model in the key
### Probe
You store results under the passage's id. Then the text changes. What happens?
### Probe answer
The id exists, so it's skipped, and the vector belongs to the old text. The key must contain the hash of the text and the model's version.
### Hard
Halfway through, the provider releases a new model version under the same name.
### Hard answer
Then half of the vectors aren't comparable with the other half. Use a fixed version name. If there isn't one, a control passage is calculated again every hour and compared with its first vector.
### Strong
"The key is hash of the text plus model version. I send blocks of 100, with at most 8 at the same time, and save each block at once. After a crash, an anti join finds what's missing. Before starting: 5 million × average length × price, and a limit that stops the job. A second run costs nothing, as everything's already there."
### Revise
PY-17, PY-11, PY-18

## Q: Dashboard and communication
The board saw a demo and wants to go live in two weeks. In your test, 7% of the answers are wrong. What do you say?
### Checks
- Translates 7% into consequences
- Separates harmless and dangerous mistakes
- Proposes a smaller, safe start
- Names conditions for more
- Doesn't only say no
### Probe
"People make mistakes too." What do you answer?
### Probe answer
True, and we should compare: how many wrong answers does support give today? But a person makes one mistake once. The assistant makes the same one 10,000 times, in writing.
### Hard
Which 7% would you accept?
### Hard answer
"I didn't find it" for a question that's in the manual: acceptable. A wrong price, wrong safety advice or somebody else's order: 0, and secured by technology and not by hope.
### Strong
"With 10,000 questions a day, 7% are 700 wrong answers daily. 600 of them are harmless, 100 aren't. I suggest: in two weeks for our own support staff, who check each answer. That already helps, and we collect real mistakes. For customers in eight weeks, first for product explanations, without prices. I'll show the number of dangerous mistakes every week."
### Revise
BI-01, CASE-24, DE-25
