---
id: NB-02
title: Window functions when values are equal
kind: SQL
level: Senior
minutes: 45
covers: SQL-04, SQL-05, SQL-12
summary: Latest row, running balance, top sellers and a seven-day sum. Ties and missing days decide whether you're right.
---
All four questions are easy when every timestamp is different and no day is missing. The checks remove that comfort.
```data
create table status(event_id int, order_id text, state text, ts timestamp);
insert into status values (1,'A','placed','2026-03-01 09:00'),(2,'A','paid','2026-03-01 09:05'),(3,'B','placed','2026-03-01 10:00'),(4,'A','sent','2026-03-02 08:00');
create table movement(id int, day date, amount int);
insert into movement values (1,'2026-03-01',100),(2,'2026-03-02',-30),(3,'2026-03-05',50),(4,'2026-03-09',-20);
create table sale(shop text, product text, qty int);
insert into sale values ('X','tea',9),('X','milk',7),('X','bread',3),('Y','tea',4),('Y','jam',2);
```
## The latest state of each order
Return `order_id` and `state`: one row per order. If two events have the same time, the higher `event_id` is the later one.
```check
@the data as shown | | ('A','sent'),('B','placed')
@two events in the same minute | insert into status values (5,'B','paid','2026-03-01 10:00'); | ('A','sent'),('B','paid')
@an old event arrives last | insert into status values (6,'A','packed','2026-03-01 20:00'); | ('A','sent'),('B','placed')
```
### Hint
The order of a window needs to be complete: no two rows may be equal in it.
### Solution
```sql
select order_id, state from status
qualify row_number() over (partition by order_id order by ts desc, event_id desc) = 1
```
`event_id` settles ties, so the same data always gives the same answer. Without `qualify`, put the row number into a subquery and filter outside.
### Trap
```sql
select order_id, state from status s
where ts = (select max(ts) from status where order_id = s.order_id)
```
With equal times, both rows have the maximum. Order B now appears twice, and the next join counts it twice.
## A running balance
Return `id`, and `balance` after each movement, in the order of `day`, then `id`.
```check
@the data as shown | | (1,100),(2,70),(3,120),(4,100)
@two movements on one day | insert into movement values (5,'2026-03-02',10); | (1,100),(2,70),(5,80),(3,130),(4,110)
```
### Hint
With `order by`, the default window frame is `range`. What does "range up to the current row" include when two rows have the same day?
### Solution
```sql
select id, sum(amount) over (order by day, id rows between unbounded preceding and current row) as balance
from movement
```
`rows` counts rows, and `id` makes the order complete. Say both in an interview: the frame and the tie.
### Trap
```sql
select id, sum(amount) over (order by day) as balance from movement
```
The default frame takes in all rows with the same `day`. Both movements of 2 March show 80, and the balance in between is never visible.
## The two best sellers per shop
Return `shop` and `product` for the two products with the highest quantity. If products are tied for second place, **return all of them**.
```check
@the data as shown | | ('X','milk'),('X','tea'),('Y','jam'),('Y','tea')
@a tie for second place | insert into sale values ('X','rice',7); | ('X','milk'),('X','rice'),('X','tea'),('Y','jam'),('Y','tea')
@a tie for first place leaves no room for third | insert into sale values ('X','rice',9); | ('X','rice'),('X','tea'),('Y','jam'),('Y','tea')
@a product sold in several rows | insert into sale values ('Y','oil',1),('Y','oil',2); | ('X','milk'),('X','tea'),('Y','oil'),('Y','tea')
```
### Hint
Compare `row_number`, `rank` and `dense_rank` on the quantities 9, 7, 7 and on 9, 9, 7. And check the grain of the table first.
### Solution
```sql
select shop, product from (
  select shop, product, rank() over (partition by shop order by sum(qty) desc) as r
  from sale group by shop, product)
where r <= 2
```
Group first, since a product can have several rows. `rank` keeps ties and leaves a gap after them, so two first places use up both places.
### Trap
```sql
select shop, product from (
  select shop, product, dense_rank() over (partition by shop order by sum(qty) desc) as r
  from sale group by shop, product)
where r <= 2
```
`dense_rank` leaves no gap. After two products in first place, the third product also gets number 2, and a "top two" has three products without a tie for second place.
## The last seven days
For each movement day, return `day` as text and `total`: the sum of all movements in the **seven calendar days** that end on that day.
```check
@the data as shown | | ('2026-03-01',100),('2026-03-02',70),('2026-03-05',120),('2026-03-09',30)
@two movements on one day give one row | insert into movement values (5,'2026-03-09',5); | ('2026-03-01',100),('2026-03-02',70),('2026-03-05',120),('2026-03-09',35)
```
### Hint
Seven days aren't seven rows. A frame can be measured in time: `range between interval 6 days preceding and current row`.
### Solution
```sql
select strftime(day, '%Y-%m-%d') as day,
       sum(sum(amount)) over (order by movement.day range between interval 6 days preceding and current row) as total
from movement group by movement.day
```
9 March looks back to 3 March, so only 50 and −20 count. If your engine has no interval frame, join to a calendar and then use `rows`.
### Trap
```sql
select strftime(day, '%Y-%m-%d') as day, sum(sum(amount)) over (order by movement.day rows between 6 preceding and current row) as total
from movement group by movement.day
```
Six *rows* back reaches 1 March, eight days ago. The error only appears when days are missing, so a test without gaps never finds it.
