---
id: DM-10
title: Bridge tables: one bank account, two holders
area: Dimensional modeling
minutes: 50
visual: dm10
labs: sql/38_dm_bridge.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Many-to-many without double counting. Weights, dates, and why "how much do our West customers have?" is really two questions.
---
## Candidate
A bank reports balances by customer. Accounts can have several holders:

- A1: held by Ada and Bo. On 10 February Bo leaves and Cy joins
- A2: held by Ada

At the end of January A1 has 1,000 and A2 has 500. The report shows 3,500 instead of 1,500.

Ada and Bo live in West, Cy in East. The head of West asks: **"How much money do our customers have with us?"**

Design the model. What do you answer?

## Learn
### Many to many
One account has many holders, and one holder has many accounts. If you join them to balances, each balance appears once per holder. A **bridge table** holds the pairs: one row per account, customer and period.

### Two honest answers
| Question | How | Adds up to the bank's total? |
|---|---|---|
| **Share:** what part belongs to them? | balance × weight | yes |
| **Access:** how much are they connected to? | full balance, each account once | no, and it shouldn't |

Neither is wrong. Confusing them is.

### Weights
- The weights of one account add up to 1, on each day.
- Equal shares are a convention. The bank must agree, because the law or the contract may say something else.

## Trap
**A plain join:**

{{table:38_dm_bridge:wrong_plain_join}}

January has 1,500 and the report shows 3,500: A1 counts three times, once for each person who has *ever* held it.

**Weights, but no dates:**

{{table:38_dm_bridge:wrong_no_dates}}

Better, and still wrong. A1 has two sets of weights, before and after 10 February. Without a date condition, they add up to 2.

## Solution
**1. Join the bridge with the date of the balance,** and multiply by the weight:

{{sql:38_dm_bridge:allocated}}

{{table:38_dm_bridge:allocated}}

The February shares add up to 1,700, the bank's total. The last column doesn't, on purpose: A1 is there for both Ada and Cy.

**2. Answer the head of West with both numbers:**

{{table:38_dm_bridge:region_question}}

For the last column, each account is counted **once** if any holder lives there. That uses `exists`, not a join. In January the plain join gives 2,500 for West, because both holders of A1 live there.

In February, East and West together have access to 2,900, although the bank holds 1,700. Never add that column.

**3. Two tests after each load:**

{{table:38_dm_bridge:tests}}

### The model
| Table | One row is | Key |
|---|---|---|
| `fact_balance` | one account on one day | date, account |
| `bridge_account_holder` | one holder of one account for one period | account, customer, `valid_from` |
| `dim_customer` | one customer | `customer_key` |

Account 1 → many bridge rows, many → 1 customer. The fact doesn't touch the customer directly.

**Lineage:** account system → balances and holder contracts → bridge with weights → two named measures: "balance share" and "balance access".

### 60–90 second answer
"Accounts and customers are many to many, so joining them repeats each balance per holder. I'd put a bridge between them: account, customer, weight, and valid dates. The report joins it on the account and on the balance date, and multiplies by the weight. Then the customers add up to the bank's total. Without the date condition, old and new holders are both counted. But the head of West may mean something else: accounts with at least one holder in West. For that I count each account once with `exists`, and I'd say clearly that this number can't be added over regions. A test checks that the weights add up to 1 for each account and day."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| A holder without a share, such as a guardian | Equal weights give them money | A role in the bridge, weight 0 |
| Holders change every month | The bridge grows | Fine: it grows with changes, not with days |
| A diagnosis list per patient visit | The same shape | A bridge from a group of diagnoses; a main diagnosis as a simple column |
| Users filter on two customers at once | Access counts A1 twice | Count distinct accounts first, then add balances |

## Followups
1. Q: The BI tool joins automatically. How do you keep users from the wrong total?
   A: I publish measures, not columns. "Balance share" has the weight built in. "Balance access" counts each account once. The raw balance is hidden when customers are in the report. And the totals row of the access measure is computed over accounts, not added up.
2. Q: Can you avoid the bridge?
   A: If one holder matters most, put "main holder" in the account. It's simple, it adds up, and it covers most reports. Keep the bridge for the questions that need everyone. A fixed number of columns, holder 1 to 3, is what I'd avoid: every query needs three conditions, and the fourth holder is lost.
3. Q: Why not store the balance per holder in the fact?
   A: Then the balance of an account is spread over several rows, and any change of holders rewrites facts. It also fixes one rule for dividing. With the bridge, the rule can change without touching balances.
4. Q: Weights of 0.33, 0.33 and 0.33. Problem?
   A: They add up to 0.99, and the bank is missing 1%. Store fractions with enough digits, give the rest to one holder, and test for exactly 1. For amounts, round at the end and give the last cent by a rule.
5. Q: Power BI offers a relationship that filters in both directions. Does that solve it?
   A: It lets a customer filter reach the balances through the bridge, so for one customer, the access number is right. With bigger models it can create ambiguous paths and slow queries. I'd enable it inside the one measure that needs it, not for the whole model.
6. Q: How does it scale to 100 million accounts?
   A: Most accounts have one holder, so the bridge is only slightly bigger than the account table. It joins on the account key, so lay out both by account. The dates need a range condition after an equality join, which is cheap when there are few periods per account.

## Cards
- Q: [Definition] What is a bridge table? | A: A table between a fact and a dimension that are many to many. One row per pair, usually with a weight and valid dates.
- Q: [Trap] Balances are joined to account holders. Why is the total too high? | A: Each balance is repeated once per holder.
- Q: [Correctness] What must be true of weights? | A: They add up to exactly 1 per account on each day.
- Q: [Trap] The bridge has weights, and the total is still doubled. Likely cause? | A: No date condition, so old and new holders are both counted.
- Q: [Definition] Share against access? | A: Share divides the balance and adds up. Access counts the full balance for each holder and doesn't add up.
- Q: [Technique] How do you total balances of accounts with any holder in West? | A: With EXISTS, so each account counts once.
- Q: [Alternative] Simplest alternative to a bridge? | A: One main holder as a column of the account.
- Q: [Trap] Weights of 0.33 for three holders? | A: They add up to 0.99. One percent of the money disappears.
- Q: [Example] Name another many-to-many that needs a bridge. | A: Diagnoses of a patient visit, or categories of a product.
- Q: [BI] How do you keep users from summing repeated balances? | A: Publish named measures with the weight built in, and hide the raw column.

## References
- [Kimball Group: multivalued dimensions and bridge tables](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/multivalued-dimension-bridge-table/)
- [Microsoft: many-to-many relationships](https://learn.microsoft.com/en-us/power-bi/guidance/relationships-many-to-many)
