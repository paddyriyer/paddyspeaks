---
id: CASE-21
title: Cloud costs: who pays for the machines that nobody used?
area: Cloud cost management
minutes: 75
visual: case21
labs: sql/78_case_finops.sql, python/cases/rules_2.py, python/cases/runtime.py, python/tests/test_cases.py, spark/case_plans.py, evidence/CASE-21/EVIDENCE.md
summary: Only half of the bill has an owner. Divide shared costs so that the sum is right, and the idle part stays visible.
---
## Phase 1
A company's cloud bill rises by 8% every month. (An invented number.) The CTO wants each team to see its own costs. The first version shows tagged costs per team, and the teams are pleased: together, they only cost half of the bill.

You have the daily bill (6 million lines), usage of shared clusters, and tags that teams set themselves, or don't. What do you ask, and what's the first rule?

### Answer
**The first rule: the sum over all teams equals the bill.** What can't be assigned is a line of its own and doesn't disappear.

| Question | Why |
|---|---|
| Should teams only *see* the costs (showback), or *pay* them (chargeback)? | With real money, people argue about each cent |
| How are shared costs divided: by usage, equally, by reservation? | A business decision |
| Who bears unused capacity? | The most important question of all |
| List price, or price after discounts? | A discount depends on the entire company |
| When is the bill final? | Providers correct it for days |
| How is an annual commitment paid in January distributed? | Otherwise January explodes |

**KPIs:** cost per team, share without an owner, share of idle capacity, and **cost per unit** (per order, per customer). The last shows if 8% is growth or waste.

**Freshness:** daily, for the day before yesterday. **Reconciliation:** monthly, against the invoice, to the cent.

**Access:** each team sees all teams. Comparison helps, and there are hardly any secrets in here.

## Phase 2
Design the model. Then handle this: **the platform team itself uses the shared cluster, and its costs are passed on to all teams, who in turn...** Costs of costs.

### Answer
| Table | One row is | Notes |
|---|---|---|
| `fact_bill_line` | one line of the provider's bill | Unchanged, with file and version |
| `fact_usage` | cluster, team, hour | Core hours, memory hours |
| `fact_allocated` | one bill line, one team, one **rule** | Amount; the sum per line equals the line |
| `dim_resource` | one version of a resource | Owner and tags, Type 2 |
| `dim_team` | one version of a team | With its parent |

`fact_allocated` contains the *way* a cost got there: direct, shared by usage, idle, not assigned. Nobody accepts a number they can't trace.

**The complication** is a chain, or even a circle. Solve it in fixed steps:
1. Direct costs to their teams, including the platform team
2. The platform team's total to all *others*, by usage
3. Stop

One pass, a fixed order, no circles. Iterating until it converges is possible, and no one could explain the result.

Each step writes its own rows with a step number. The sum after each step is the bill.

**Owners change:** a resource that moved in March belongs to the old team until then.

## Phase 3
Write the allocation. Cluster K1 cost 100 and was used for 70 of 100 possible core hours. One line has no tag at all. Show two wrong versions first: only tagged costs, and a division by usage alone.

### Answer
**Only tagged costs:**

{{table:78_case_finops:wrong_tagged_only}}

Together 110 of 225. More than half is missing, and nobody sees it.

**The cluster, divided by hours used:**

{{table:78_case_finops:wrong_usage_only}}

Two problems. The sum is 100.01, because each part was rounded. And 30 unused hours have been hidden in everybody's costs: a team pays 42.86 for 30 hours that cost 30.00. If another team leaves the cluster, its price rises, though it did nothing.

**Correct: capacity is the denominator, idle is a line, and cents are divided exactly.**

{{sql:78_case_finops:allocated}}

{{table:78_case_finops:allocated}}

{{table:78_case_finops:check}}

- **Idle** belongs to whoever decides on the size of the cluster. Usually that's the platform team.
- **Not assigned** is a task: find the owner.
- The integer division rounds down, and the remaining cents go to the largest remainders. The sum is exact.

## Phase 4
The provider delivers the bill several times: each day for the current month, with corrections up to ten days back. Usage data sometimes arrives a day later than costs. Write the allocation per cluster and day.

### Answer
{{py:python/cases/rules_2.py:allocate}}

Costs, usage and capacity of a cluster-day come into one list. Whatever arrives, the day is calculated again.

- **Costs, but no usage yet:** everything is "not assigned". When the usage arrives, this changes by itself. A temporary state is shown as what it is.
- **More used than capacity:** possible with measuring errors or automatic growth. Then there's no idle part, and it's divided by usage. Count these cases.
- **Corrections by the provider:** negative lines and new versions are normal. So amounts below 0 are allowed. Check only that they're whole cents.

**Loading:** the provider replaces the whole month's file. Read a complete delivery, compare the number of lines and the sum with its manifest, then replace the month in one step. Mixing two deliveries gives double costs.

**Precision:** cloud bills have amounts such as 0.0000123. If you round each line to cents, the sum is wrong by a lot. In production I'd calculate with a decimal type or with millionths, and round only at the end. Our lab uses cents because the principle is the same.

**A closed month** is frozen. Corrections go into the next one.

## Phase 5
The bill has 6 million lines, 60% of them without a resource id. The join to the table of owners has one task that takes much longer than the others. Which one, and why does it do any work at all?

### Answer
Lines without an id all have the key NULL. In a left join they must be kept, so they're shuffled, and all NULLs land in **one** partition. There they find nothing, because NULL never equals anything. 3.6 million rows are sent, sorted and passed through for no result.

| Variant (Spark 4.3.0, 4 local cores) | Median (s) | Task time (s) | Read (MB) | Shuffle written (MB) |
|---|---:|---:|---:|---:|
| NULLs in the join | {{CASE-21:1_untagged_lines_in_the_join:median}} | {{CASE-21:1_untagged_lines_in_the_join:task_s}} | {{CASE-21:1_untagged_lines_in_the_join:input_bytes}} | {{CASE-21:1_untagged_lines_in_the_join:shuffle_write}} |
| NULLs around the join | {{CASE-21:2_untagged_lines_around_the_join:median}} | {{CASE-21:2_untagged_lines_around_the_join:task_s}} | {{CASE-21:2_untagged_lines_around_the_join:input_bytes}} | {{CASE-21:2_untagged_lines_around_the_join:shuffle_write}} |

**The repair:** divide it. Lines with an id go through the join, lines without get "no owner" directly, and `union all` puts both together. The result is identical.

The shuffle fell by more than half. The time fell by less, because the detail text has to be read twice.

**Alternatives:**
- An `inner join` avoids the problem, because Spark drops NULLs before the shuffle. But the lines would be missing, and with them more than half of the bill.
- With a small owner table, a broadcast join needs no shuffle at all. That would be my first choice, and here it was switched off to show the effect.
- Adaptive execution can split large partitions in a left join, once they exceed its limits. In this test they were too small.

**In general:** look at the most frequent value of a key before joining. Very often it's NULL, an empty text, `0` or `unknown`.

## Phase 6
Design the page for team leads. They're engineers, not accountants, and they'll look at it if it helps them, and not because the CTO wants it.

### Answer
1. **What changed?** The five largest changes against last week, by resource. "Cluster X: +340, since Tuesday." That's actionable; a total isn't.
2. **What does it cost per unit?** Cost per thousand orders. If orders doubled and the costs too, all is well.
3. **What's wasted?** Idle share, disks without a machine, jobs that fail and still cost. With an amount per month, and a link to the place where it can be switched off.
4. **How did this number come about?** Direct, shared, rule. One click to the bill lines.

**For the CTO:** total, share without an owner, idle share, commitments used. The share without an owner should fall each month. I'd make that a goal for the first half year, before anyone pays.

**A forecast** for the month with a range. And the last two days are drawn paler, since they'll still change.

No ranking of "most expensive team". The search team will always be more expensive than the HR tool.

## Phase 7
On Friday at 17:00, the daily cost is four times as high as usual. The report shows it as "not assigned". Nobody has reported a problem. What do you do?

### Answer
1. **Real or a mistake in the report?** Look at the provider's own console. Two minutes. If it's normal there, a delivery was loaded twice, and it can wait until Monday.
2. **If it's real:** it costs money each hour, also at the weekend. So find it now. By service, region, account, start time.
3. **Usual suspects:** a job that restarts for ever; a test environment with 200 machines that nobody switched off; a query that reads the entire history each minute; copying data between regions.
4. **An unknown region or unknown machines:** think of a stolen key. Then it's a security incident. Call security, block the key, and don't delete traces.
5. **Who started it?** "Not assigned" means no tag. The provider's audit log knows the identity.
6. **Stop it,** but ask first if it could be production. When in doubt, limit it and don't delete.
7. **Prevent:** alarms on spending *per hour* at the provider, not in our daily report. Limits per account. No creation without a tag, enforced by a policy. Test environments end by themselves in the evening.

The lesson: our report is one to two days late. It's for understanding and not for alarms.

## Phase 8
Defend it. "Our provider has a cost tool. There are products for this. Why build it? Why not divide everything equally? And will it save anything?"

### Answer
- **The provider's tool** is right for the first look, and for alarms. It doesn't know who uses a *shared* cluster, or how many orders we had. That's where our own data starts.
- **Products:** with several clouds and hundreds of teams, I'd buy one, and deliver our usage data to it. Building it ourselves has to be cheaper than what we save. I'd calculate that honestly, with working time included.
- **Dividing equally:** simple, and fine for small shared costs, such as monitoring. For large clusters, it rewards those who waste.
- **By reservation instead of usage?** Fairer when teams reserve capacity and block it for others. Then idle time inside a reservation belongs to that team.
- **Does it save?** A report alone saves nothing. Savings come from three or four decisions: smaller clusters, commitments, deleted data, better queries. I'd follow each with an amount, before and after.
- **Limits:** costs are only one side. A team that saves 1,000 and gets slower for customers hasn't saved. Show service quality beside it.
- **Scaling:** the bill grows with the number of resources. Keep line details for 90 days, then daily sums.

## Cards
- Q: [Rule] What must hold for every cost allocation? | A: The sum over all teams, plus idle and not assigned, equals the bill.
- Q: [Trap] A shared cluster is divided by hours used. What's hidden? | A: The idle capacity. Divide by capacity and show idle as its own line.
- Q: [Performance] Left join with 60% NULL keys. What happens? | A: All NULLs go to one partition and never match. Take them around the join with union all.
- Q: [Difference] Showback or chargeback? | A: Teams see their costs, or really pay them. Start with the first.
- Q: [Metric] The bill grows by 8% a month. Is that bad? | A: Look at the cost per unit, for example per order.
- Q: [Rounding] Why does the sum of rounded shares not equal the bill? | A: Each is rounded alone. Round down and distribute the rest by largest remainder.
- Q: [Incident] Costs explode in an unknown region. What must you think of? | A: A stolen key. Treat it as a security incident.

## References
- [FinOps Foundation: allocation](https://www.finops.org/framework/capabilities/allocation/)
- [FOCUS: open cost and usage specification](https://focus.finops.org/)
- [OpenCost: specification](https://opencost.io/docs/specification/)
- [Spark: optimizing skew join](https://spark.apache.org/docs/latest/sql-performance-tuning.html#optimizing-skew-join)
