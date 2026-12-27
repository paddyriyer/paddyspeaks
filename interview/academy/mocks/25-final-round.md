---
id: MOCK-25
title: "Final round: one problem from A to Z"
level: Principal
minutes: 60
summary: A lottery with online tickets. Requirements, model, SQL, failure and defence, in one hour, without a change of topic.
---
## Q: Business requirements and grain
A state lottery sells tickets in 4,000 shops and online. Before each draw, it must be proven which tickets were sold. The regulator checks. Design the data for this. Your first five questions?
### Checks
- Until when does a sale count: the exact deadline and whose clock
- What happens to tickets that arrive late from offline shops
- What proof does the regulator want
- How is a cancelled ticket treated
- Who may see who's playing
### Probe
A shop was offline. 40 tickets sold at 18:55 arrive at 19:20. The draw was at 19:00. Do they count?
### Probe answer
The rules decide this, not the technology. The data has to have both times and a proof from the terminal, such as a signature. Without proof, somebody could "sell" after the draw.
### Hard
Why isn't a normal sales table enough for the proof?
### Hard answer
Because an administrator can change it. You need something unchangeable: a sealed file with a checksum before the draw, handed to a third party. Then each later change is visible.
### Strong
"This is less about analysis than about evidence. So: which moment closes sales, who measures it, and what's handed over *before* the draw? I'd store each ticket with the time of sale and time of arrival. At the deadline, a file with all tickets and its checksum goes to the regulator. Everything after it's a separate list with a reason."
### Revise
DM-14, DE-25, CASE-14

## Q: Dimensional modeling and architecture
Draw me the model: tickets, draws, winnings, payouts. One ticket takes part in five draws and has twelve rows of numbers.
### Checks
- Ticket, row and participation in a draw are different grains
- Price belongs to the ticket and is divided only by a rule
- Winnings per row and draw
- Payout as an event of its own
- No join of rows and draws with the price
### Probe
Revenue per draw: how do you calculate it if the ticket pays for five?
### Probe answer
Divide the price into five parts in whole cents, with a fixed rule for the remainder, and count each part on the day of its draw. The sum must equal the price.
### Hard
Winnings that nobody collects expire after three years. Where's that?
### Hard answer
"Won", "paid out" and "expired" are three events. The open amount is their difference at a date, a balance. It's a debt in the accounts, so it must be right on each day.
### Strong
"`ticket`, one row per ticket with the price. `ticket_row`, one per row of numbers. `participation`, one per ticket and draw, with its share of the price. `win`, one per row and draw that won. `payout`, one per payment. Rows and draws only meet when determining the winners, and there no price is carried along, or it would count sixty times."
### Revise
DM-02, DM-12, CASE-19

## Q: Advanced SQL correctness
Find the winners: each row has six numbers, the draw as well. Which rows have at least three right, for 30 million rows? Sketch it and say how you check it.
### Checks
- Numbers as rows or as a bit set, with the count of matches
- Only rows that take part in this draw
- One result per row and draw
- Independent second calculation
- Comparison with the expected number of winners
### Probe
How do you know that your number of winners is plausible?
### Probe answer
The probability is known. For three or more right with 6 of 49, it's about 1.9%. With 30 million rows, I expect about 560,000. 5,000 or 5 million would be an error.
### Hard
Two independent programs give different results for one row. What now?
### Hard answer
No payout until it's explained. Look at this row by hand. That's the purpose of two calculations: they aren't for choosing the nicer one, but for stopping.
### Strong
"I store the six numbers as a 49-bit integer. Then `bit_count(row & draw) >= 3` is one calculation per row, in one pass without a join to numbers. A second version, written by somebody else, uses single numbers and `group by`. Both have to agree on every row, and the total has to fit the probability. Only then are winnings released."
### Revise
SQL-22, SQL-24, CASE-11

## Q: Data quality and recovery
Ten minutes before the deadline, the connection to 600 shops breaks down. Sales go on there. What happens in your system, and who decides what?
### Checks
- Terminals store signed tickets locally
- The state is visible: which shops are missing
- The decision on postponing isn't the engineer's
- Prepared rules and not improvisation
- The late list is separate and complete
### Probe
What do you give the person who has to decide, and when?
### Probe answer
Within two minutes: 600 of 4,000 shops, about so many tickets by the usual sales at this time, expected duration unknown. And the two prepared options with consequences.
### Hard
They ask: "Can't you just let the late ones in?"
### Hard answer
Technically yes, and that's exactly why not without a decision by the lottery and the regulator. The moment I accept tickets after the deadline without a rule, the proof is worth nothing.
### Strong
"The terminals continue to sell only if the rules allow it, and sign each ticket with a time. The dashboard shows missing shops within a minute. The head of the draw decides whether to wait, by a rule that was agreed with the regulator beforehand. My job is to give them the number and carry out the decision, and to log who decided what, and when."
### Revise
DE-20, CASE-22, DE-17

## Q: Dashboard and communication
Defend your design against me. I'm the regulator, and I say: "I don't trust your system. Prove that no ticket was added after the draw."
### Checks
- Proof doesn't depend on trust in the operator
- Checksum handed over before the draw
- Shows how a manipulation would be noticed
- Admits what the system doesn't prove
- Speaks clearly and without jargon
### Probe
"And if you've manipulated the file *before* handing it over?"
### Probe answer
Before the draw, that brings nothing, since nobody knows the numbers. That's the point of the order: first the file is sealed, then the draw.
### Hard
"And if the draw is manipulated?" Your answer?
### Hard answer
My system doesn't prove that, and I'd say so. The draw has its own supervision. I prove one thing: the list of tickets existed before the numbers.
### Strong
"You don't have to trust me. At 19:00 you received a file and calculated its checksum yourself. At 19:05 the numbers were drawn. Each winner must be in *your* file. If I'd added a ticket afterwards, it'd be missing there. And if I'd changed a single digit, the checksum would be different. What this doesn't prove is that a shop sold fairly. For that, there's the terminal's signature and your inspections."
### Revise
CASE-14, DE-22, BI-01
