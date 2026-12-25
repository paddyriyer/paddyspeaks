---
id: DM-11
title: Hierarchies: uneven levels, reorganisations and a loop
area: Dimensional modeling
minutes: 55
visual: dm11
labs: sql/39_dm_hierarchy.sql
evidence: EXECUTED on DuckDB (correctness only)
summary: Fixed level columns lose Legal. A closure table keeps everyone, survives a reorganisation, and has one trap of its own.
---
## Candidate
Costs are booked to units of an organisation:

- Company → Sales → West → Team 1
- Company → Sales → East → Team 2
- Company → **Legal** (nothing below it)

February costs: Team 1 100, Team 2 50, Legal 30, and 10 booked directly on West. The report by division shows 150. The company spent 190.

On 1 March **Team 1 moves from West to East**. The head of East asks why their February costs are lower than their March costs, and whether they can be compared.

Design the hierarchy.

## Learn
### Three ways to store a tree
| Form | One row is | Good | Bad |
|---|---|---|---|
| Level columns: team, region, division | one unit | easy for users, fast | uneven trees and new levels |
| Parent column | one unit with its parent | how sources store it | each question needs recursion |
| Closure table | one pair: a unit and anything below it, or itself | any depth with a simple join | more rows; must be rebuilt |

An uneven tree is called **ragged**. Legal has no region and no team.

### Three organisation questions
- **As it was:** February with February's structure.
- **As it is now:** February with March's structure, so that months can be compared.
- **As it will be:** the plan for next year. Also just another version.

## Trap
Join through fixed levels, team to region to division:

{{table:39_dm_hierarchy:wrong_fixed_levels}}

40 is missing: Legal has no team level, and the 10 on West weren't booked to a team. Inner joins dropped both.

## Solution
**1. Build the closure table,** one tree per month. Each unit is its own ancestor at depth 0:

{{sql:39_dm_hierarchy:closure}}

{{table:39_dm_hierarchy:closure}}

**2. Join the costs to it.** Now every unit has a total, at any depth:

{{table:39_dm_hierarchy:rollup}}

Company is 190, and Legal is there. In March, East rises to 150 because Team 1 brought its costs along.

**3. Compare like with like.** February costs with the March structure:

{{table:39_dm_hierarchy:restated}}

So East didn't spend more. It got a team. Offer both views, with clear names: "organisation at the time" and "current organisation".

### The trap in the closure table
Don't add over all ancestors:

{{table:39_dm_hierarchy:wrong_total}}

Each cost is there once for itself and once for each level above. Always choose **one** ancestor, or a set where none contains another.

### Check for loops first
A wrong entry can make X report to Z, Z to Y and Y to X. Recursion would never end, or these units would disappear. Keep the path and stop when a unit appears twice:

{{table:39_dm_hierarchy:cycle}}

### The model
| Table | One row is | Key |
|---|---|---|
| `fact_cost` | one unit, one month | month, unit |
| `org` | one unit under one parent for one period | unit, `valid_from` |
| `org_tree` | one ancestor and one unit below it, in one month | month, ancestor, unit |

**Lineage:** HR system → `org` with dates → loop check → `org_tree` → cost report.

### 60–90 second answer
"Fixed levels lose units that aren't at the expected depth: Legal has no team, and some costs sit on a region. I'd keep the parent relationship with valid dates, and build a closure table: one row per ancestor and descendant, including each unit with itself. Costs join on the unit, and the report picks an ancestor, so any depth works. For the reorganisation I build one tree per month. Then I can show February as it was, or February in today's structure, which is the fair comparison. Two dangers: never sum over all ancestors, because each cost is repeated per level. And check for loops before building the tree."

## Complications
| Change | What breaks | Smallest correct change |
|---|---|---|
| A unit reports to two managers | It isn't a tree any more | Weights as in DM-10, or one main line |
| A level is added between division and region | Level columns shift | Nothing changes in the closure table |
| Users want to drill down in a BI tool | Tools like fixed levels | Also publish level columns, with the last value repeated downwards |
| A move is entered three weeks late | Reports have used the wrong tree | Correct the dates and rebuild the months concerned |

## Followups
1. Q: How large is a closure table?
   A: Units times average depth. 100,000 units with a depth of 8 is 800,000 rows, which is small. One tree per month for five years is 48 million. Then I'd store valid dates and not a copy per month, or keep only the trees that changed.
2. Q: Why repeat the last value downwards in level columns?
   A: So that Legal appears as division Legal, region Legal, team Legal. Joins and drill-downs then have no gaps, and totals are complete. The price is that a report by team shows a "team" that isn't one. I'd flag these rows.
3. Q: The database supports recursive queries. Why store the tree at all?
   A: For one question, recursion is fine. For dashboards, each query would walk the tree again, and most BI tools can't write it. The stored tree is also tested once: no loops, and each unit exactly once under the top.
4. Q: How do you test the tree?
   A: Every unit has exactly one row with the top as ancestor. Each unit has itself at depth 0. The company total equals the sum of the costs. And there are no loops. The first test finds units without a connection to the top.
5. Q: Row-level security: a manager may see their own unit and everything below.
   A: That's another use of the closure table. Join the user to their unit as ancestor, and the descendants are what they may see. When the organisation changes, access changes with it, so decide if they may still see old months.
6. Q: Is it fair to restate last year in the new organisation?
   A: It's right for comparing performance, and wrong for "what did we report". I'd publish both. Bonuses are normally based on the organisation at the time, and that question belongs to HR, not to us.

## Cards
- Q: [Definition] What is a ragged hierarchy? | A: A tree whose branches have different depths, such as a department without teams.
- Q: [Definition] What is one row of a closure table? | A: An ancestor and one unit anywhere below it, with the depth. Each unit is also its own ancestor at depth 0.
- Q: [Trap] Costs by team, region and division are too low. Likely cause? | A: Inner joins through fixed levels drop units at other depths.
- Q: [Trap] What happens if you sum over all ancestors in a closure table? | A: Each cost is counted once per level.
- Q: [Correctness] Why must a unit be its own ancestor? | A: Otherwise costs booked directly on a unit are missing from its total.
- Q: [Scenario] East's costs jump after a reorganisation. How do you compare months? | A: Show both months in the same structure, usually the current one.
- Q: [Safety] How do you detect a loop in parent data? | A: Keep the path while walking up, and stop when a unit appears again.
- Q: [BI] How do you give a ragged tree to a tool that wants levels? | A: Fill the missing levels by repeating the last value, and flag these rows.
- Q: [Test] Which test finds units that aren't connected to the top? | A: Each unit must have exactly one row with the top as ancestor.
- Q: [Reuse] What else is a closure table good for? | A: Security: a manager sees their unit and everything below.

## References
- [Kimball Group: ragged hierarchies](https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/ragged-variable-depth-hierarchy/)
- [DuckDB: recursive queries](https://duckdb.org/docs/stable/sql/query_syntax/with)
