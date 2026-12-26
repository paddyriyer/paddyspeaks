---
id: MOCK-21
title: "Metrics: three dashboards, three revenues"
level: Senior
minutes: 45
summary: Definitions, semantic layer, charts that mislead, and a meeting with two angry people.
---
## Q: Business requirements and grain
Sales reports 12.4 million in revenue, finance 11.1, and marketing 13.0. All for March. The CEO asks which is right. What do you do first?
### Checks
- Doesn't choose one before knowing the definitions
- Asks for the query or source of each
- Looks for date, status, tax, returns, currency
- Builds a bridge between the numbers
- Names who decides
### Probe
You find: marketing counts orders, sales counts shipped goods, finance subtracts returns. Who's wrong?
### Probe answer
Nobody. They're three measures with the same name. What's wrong is the name.
### Hard
After these three explanations, 80,000 are left over. Do you stop?
### Hard answer
No. Unexplained is unexplained. 80,000 may be two errors of half a million that nearly cancel out. I'd look for it by day and by country until it's explained or a very small amount remains that finance accepts.
### Strong
"I'd draw a bridge: 13.0 ordered, minus not yet shipped, equals 12.4, minus returns and tax effects, equals 11.1. Each step with an amount. Then the CEO sees one story and not three truths. From now on they're called 'ordered', 'shipped' and 'net revenue', and only one of them is simply 'revenue'. Finance decides which."
### Revise
CASE-01, SQL-24, DM-15

## Q: Dimensional modeling and architecture
You put "margin in %" into the semantic layer. An analyst adds up the margins of 12 months and gets 380%. How do you prevent this technically?
### Checks
- Stores numerator and denominator, and not the ratio
- Defines the measure as a ratio of sums
- Marks measures that can't be added
- Explains balances and distinct counts as further cases
- A test with a case where the wrong method would show
### Probe
What about "number of customers per month"? May that be added up?
### Probe answer
No. Whoever buys in three months counts three times. For the quarter, count distinctly again, or use sketches that can be combined.
### Hard
The analyst exports to a spreadsheet and does it there. Now?
### Hard answer
Then the layer's protection ends. The export contains sums of revenue and cost beside the percentage, and the total row already calculated. Most people take what's there.
### Strong
"The layer knows revenue and cost as sums, and margin only as a formula over both, calculated at the level of the question. Then it's right for a month, a year and a country. Stock and customers have their own rules: last value, and distinct. For each measure there's a small test in which adding up would give a visibly wrong result."
### Revise
DM-12, DM-15, CASE-20

## Q: Advanced SQL correctness
A dashboard shows revenue by product category. A product can be in several categories. The sum of the bars is 18% higher than the total. A manager reports it as a bug. Is it one?
### Checks
- Many-to-many: revenue counts once per category
- Total must not be the sum of the bars
- Options: main category, weights, or a clear note
- Shows how the total is calculated separately
- Asks which question is to be answered
### Probe
Which of the options do you choose?
### Probe answer
For "how strong is this category?", full revenue in each category with a note. For "how is revenue divided?", a main category or weights that add up to 1. Two questions, two charts.
### Hard
Somebody proposes `sum(distinct amount)` for the total.
### Hard answer
That removes equal *amounts*, so two real sales at 20 euros become one. It's wrong in a way that's hardly noticed. Calculate the total without joining the categories.
### Strong
"It isn't a calculation error; it's an unexplained rule. A product in two categories counts in both. I'd calculate the total from the sales alone, and write below the chart: 'Products can be in several categories.' If the bars must add up, we need a main category. I'd ask the manager which question they have."
### Revise
DM-10, SQL-03, DM-15

## Q: Dashboard and communication
Criticise this dashboard: 14 tiles, six in red and green, a pie with 11 slices, a gauge, a line chart whose axis starts at 95%.
### Checks
- Asks who decides what with it
- Red and green alone are a problem for some people
- Pie with 11 parts can't be compared
- The cut axis exaggerates
- Proposes a replacement with fewer elements
### Probe
Is an axis that doesn't start at 0 always wrong?
### Probe answer
No. For bars yes, because their length is the message. For a line, a section can be right, for example with a temperature. It must be clear, and it mustn't suggest a crisis.
### Hard
The head of the department loves the gauge. They pay for the project.
### Hard answer
Then one gauge may stay, and beside it there's the number with target and trend. After four weeks I'd ask which one they looked at. I save my energy for the axis, since that one leads to wrong decisions.
### Strong
"What would you decide differently after looking at it? Those two or three things go to the top, with target, last year and trend. The 11 slices become a sorted bar chart. The line gets an honest axis. Colour only for what's outside the limits, together with a sign. The other ten tiles go to a second page, and I look at whether anyone opens it."
### Revise
BI-01, DM-15

## Q: Data quality and recovery
The dashboard shows 0 revenue for France today. How should it have looked, and what has to be in the model for this?
### Checks
- 0 and "no data" are different things
- Freshness per source and country
- Last known value with its date
- Uses a check before publishing
- Doesn't draw a missing day as a fall
### Probe
How does the dashboard know that France is missing?
### Probe answer
From a table with the last complete delivery per source. If it's older than expected, the value is empty and the tile says since when.
### Hard
The total for Europe contains France. What do you show there?
### Hard answer
Either the total without France, with the note "without France", for today *and* for comparison. Or yesterday's total. Never a total in which a country silently counts as 0.
### Strong
"'France: no data since 06:00, last value yesterday 1.2 million.' Technically: a row per source with 'complete until', and measures that return empty and not 0 if this is too old. The total says what's missing in it. An honest gap costs one question. A false 0 costs a morning and trust for months."
### Revise
BI-01, DE-19, DE-20
