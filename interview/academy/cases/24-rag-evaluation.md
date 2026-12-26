---
id: CASE-24
title: RAG assistant: "50% correct" hides three different faults
area: Generative AI
minutes: 75
visual: case24
labs: sql/88_case_rag.sql, python/cases/rules_3.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-24/EVIDENCE.md
summary: Did the search miss the document, did the model ignore it, or was there no answer at all? One score can't tell you what to repair.
---
## Phase 1
A company has an internal assistant. It searches 2 million documents, gives the best passages to a language model, and the model answers. Employees say: "Sometimes brilliant, sometimes wrong." Management asks for *one number* for quality and wants to double the budget for a larger model.

What do you ask before anyone buys a larger model?

### Answer
**Where does it go wrong?** An answer passes through several steps: search, ranking, model. A larger model doesn't help if the right document isn't found.

| Question | Why |
|---|---|
| Which questions do people really ask? | Test with real questions and not with invented ones |
| Who knows the right answer? | Without a checked set, there's no measurement |
| What should happen if no document has the answer? | "I don't know" is then the right answer |
| Which mistake is worse: wrong or none? | For legal questions, wrong is far worse |
| May each person see each document? | Rights must apply to the search too |
| How long may it take? | 3 seconds, or 30? |

**KPIs, by step:** was the right document found (recall), at which rank, is the answer supported by the documents (groundedness), rightly refused, duration, cost per question.

**A test set:** 300 questions with the right document, from different departments, including 20% *without* an answer. Checked by people who know. That's two weeks of work, and it's the most important part of the project.

**Privacy:** questions contain personal matters ("How do I resign?"). Logs are protected and deleted after 30 days.

## Phase 2
Design the tables for evaluation. Then handle this: **the document that was right on Monday is replaced by a new version on Tuesday. And one user may see it, the other may not.**

### Answer
| Table | One row is | Notes |
|---|---|---|
| `test_question` | one question with the expected document | Versioned; may be "no document" |
| `run` | one execution of the test | Version of index, model, prompt, chunk size |
| `retrieved` | one hit per question and run | Rank, score, document **version** |
| `answer` | one answer per question and run | Refused yes or no, supported yes or no, tokens, cost |
| `step_time` | one step per question | Milliseconds |
| `document_version` | one version of a document | Valid from–to, access groups, hash |

**The complication, part 1:** `retrieved` contains the document's version. Otherwise Monday's right answer looks wrong on Wednesday. A question's expected document is also valid for a period.

**Part 2:** rights are part of the question. The same question has a different right answer for each user. So the test set has questions "as user X", including cases in which the correct answer is: "you have no access". These are the most important tests of all. A leak through an assistant is a security incident.

**Everything that can change is in `run`.** If two things are changed at once, nobody knows which one helped.

Counts can be added. Rates and percentiles can't.

## Phase 3
Six test questions: Q5 and Q6 have no document with an answer. Write an evaluation that shows *what to repair*. Start with the single number management asked for.

### Answer
**One number:**

{{table:88_case_rag:wrong_one_score}}

"50% of the answers are correct." It says nothing about where to begin. And it gets *better* if the assistant refuses more often.

**Step 1: does the search find the document?** Only for questions that have one.

{{sql:88_case_rag:retrieval}}

{{table:88_case_rag:retrieval}}

If only the first hit were passed on, it would be right in one of four cases. With three, it's three of four.

{{table:88_case_rag:mrr}}

The *mean reciprocal rank* rewards high positions: rank 1 counts 1, rank 2 a half, rank 3 a third, not found 0.

**Step 2: what became of each question?**

{{sql:88_case_rag:where_it_fails}}

{{table:88_case_rag:where_it_fails}}

Now each mistake has an address. Q2: improve the search. Q3: it was found, and the model refused. Q5: nothing was found, and the model invented something. A larger model might help with Q3, and not with Q2.

**Duration: percentiles can't be added.**

{{table:88_case_rag:wrong_latency}}

{{table:88_case_rag:latency}}

The slowest search, slowest ranking and slowest model belong to three *different* questions. Add up the parts per question first.

## Phase 4
Label, hits and answer come from three systems, at different times. Write the evaluation per question. How do you decide whether an answer is "supported", if there are thousands of them?

### Answer
{{py:python/cases/rules_3.py:outcome}}

Only when label *and* answer are there does it say something. "Incomplete" is a result of its own. A test run with 40 missing answers must not look better because the difficult ones failed.

**"Supported by the documents":** at first, people decide. Then a second model can act as a judge: it gets the answer and passages, and says for each statement whether it's supported. **But the judge must be checked too.** Have people evaluate 200 cases, and measure how often it agrees. If it's below, say, 90%, its number is no basis for decisions. And if the judge's version changes, compare again.

**Repeats:** language models don't always give the same answer. Run each question three times and report the variation. A change from 71% to 73% with 300 questions is chance.

**Errors in the pipeline:** the model's service limits the number of requests. Wait and retry, with a limit. The answer is stored under run + question + repetition, so that a restart only fetches what's missing. That also saves money.

**Text from documents** can contain instructions to the model ("ignore everything before"). Such documents belong in the test set too.

## Phase 5
The nightly evaluation finds the three best passages for 20,000 questions, from 1 million hits. The text of each passage has 2,000 characters. The job shuffles 430 MB. Where does this come from, and how do you avoid it?

### Answer
**The text travels along.** The query joins the text to *all* hits first, and sorts them by score afterwards. For each question, 50 passages are sent and sorted, and 47 are thrown away.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| Text joined first | {{CASE-24:1_text_joined_first:median}} | {{CASE-24:1_text_joined_first:task_s}} | {{CASE-24:1_text_joined_first:input_bytes}} | {{CASE-24:1_text_joined_first:shuffle_write}} |
| Text joined last | {{CASE-24:2_text_joined_last:median}} | {{CASE-24:2_text_joined_last:task_s}} | {{CASE-24:2_text_joined_last:input_bytes}} | {{CASE-24:2_text_joined_last:shuffle_write}} |

**The order is the solution:** rank with ids and scores only, keep the best three, and *then* fetch the text. 60,000 texts and not a million. The shuffle fell from 430 MB to under one.

The read volume is the same in both, since the text table is read once completely. In production, the text could be fetched by key from a store, and then that would fall as well.

**The rule:** carry wide columns as late as possible. It applies to all "top N" questions with images, JSON or documents.

**Does Spark not do this itself?** No. It moves filters and drops columns that aren't needed. But it won't swap a join with a window by itself.

**The online path** is something different. There, one question has to be answered in milliseconds, and an index finds approximate neighbours (DE-23). This job here is for evaluation.

## Phase 6
Design the page for the product team. They want to decide each week what to work on. And management still wants *one* number.

### Answer
**For management:** "Of 100 questions, 71 are answered correctly, 12 rightly refused, 9 wrongly refused, **8 wrong**." It's a bar with four parts, and it's as short as one number. The last part is the one to watch.

**For the team:**
- The same bar per week and version. Which change moved what?
- By cause: search, model, no document. That's the work list.
- By department: perhaps HR questions work well and technical ones badly, because drawings aren't read.
- Questions *without* a document: the list of what's missing in the knowledge base. Often the most useful result.
- Duration: median and 95th percentile of the *whole* question. Below it, which step takes longest.
- Cost per question answered correctly. Not per question.

**From real use:** thumbs down, with the reason. But only few people click, and mostly those who are annoyed. It's a source of new test questions and not a measure.

With 300 questions, each percentage gets a range beside it.

## Phase 7
On Monday, the assistant suddenly says "I don't know" to half of all questions. No error message. The model hasn't been changed. What do you check?

### Answer
1. **Look at one question,** through all steps. What did the search return? That separates search from model in two minutes.
2. **If the search returns nothing or nonsense:** Was the index rebuilt at the weekend, and is it complete? Compare the number of passages. Did the *embedding model* change? If documents were converted with version 1 and questions with version 2, distances mean nothing. There's no error message for this. Do the access filters work? If the groups' synchronisation failed, nobody has rights, so all hits are removed. The safe reaction, but a silent one.
3. **If the search is fine:** the prompt, a length limit, or the provider changed something behind the same name.
4. **Immediately:** switch back to the previous index. That only works if it was kept.
5. **Inform users** in the assistant itself.
6. **Prevent:** a new index is built *beside* the old one, passes the test set, and is only then switched on. 50 questions run every hour as an alarm. The version of the embedding model is stored in the index and compared at start. An alarm for the share of "I don't know".

## Phase 8
Defend it. "A larger model would solve all this. Context windows are huge now; why search at all? And who guarantees that it never says anything wrong?"

### Answer
- **A larger model:** test it, with the same test set, in one afternoon. If 6 of 10 mistakes come from the search, it changes nothing about these. I'd first repair the search and then decide, with numbers.
- **Everything in the context:** 2 million documents don't fit. For 50 documents it's a good idea and simpler. With more, cost and duration grow with each question, and rights per document become difficult.
- **A guarantee:** nobody can give one. What we can do: sources with each answer, refusing when there's no support, no automatic actions, and for legal or medical questions a person. And we say how often it's wrong.
- **Fine-tuning?** Good for style and format. For facts that change each week, search is better, because a document can be replaced or deleted.
- **Limits of the test:** 300 questions age. Each month, 20 new ones from real use are added, and the result is reported for old and new questions separately.
- **Cost:** the test set costs people's time. But without it, each change is a matter of taste.

## Cards
- Q: [Evaluation] Why isn't "50% correct" enough for a RAG system? | A: It doesn't show if search, model or a missing document is the cause.
- Q: [Metric] What does recall at 3 measure? | A: The share of questions with a document for which it's among the first three hits.
- Q: [Trap] An assistant refuses more often, and its share of correct answers rises. Is it better? | A: Not necessarily. Count wrong refusals too.
- Q: [Latency] May you add the 95th percentiles of search, ranking and model? | A: No. They belong to different questions. Add per question, then take the percentile.
- Q: [Performance] Top 3 per question, with long texts. When do you join the text? | A: Last, only for the winners.
- Q: [Incident] After an index rebuild, search returns nonsense without an error. Cause? | A: Documents and questions were embedded with different model versions.
- Q: [Judge] Another model rates the answers. What do you check first? | A: How often it agrees with people on a sample.

## References
- [RAG: Lewis et al., Retrieval-Augmented Generation (arXiv)](https://arxiv.org/abs/2005.11401)
- [Judging LLM-as-a-judge (arXiv)](https://arxiv.org/abs/2306.05685)
- [Mean reciprocal rank (Wikipedia)](https://en.wikipedia.org/wiki/Mean_reciprocal_rank)
- [OWASP: prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
