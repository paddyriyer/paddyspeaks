---
id: NB-01
title: Joins that change your totals
kind: SQL
level: Senior
minutes: 45
covers: SQL-02, SQL-03, SQL-22, SQL-24
summary: Four queries on orders, payments and refunds. Each obvious answer gives a believable, wrong number.
---
You have a small shop database. Every table is tiny, so you can check each result by hand. The checks also run your query on data that's a little less friendly.
```data
create table customer(customer_id int, name text, region text);
insert into customer values (1,'Ana','North'),(2,'Ben','South'),(3,'Cleo','South'),(4,'Dev','North');
create table orders(order_id int, customer_id int, amount decimal(10,2));
insert into orders values (10,1,100),(11,1,50),(12,2,80),(13,3,20);
create table payment(order_id int, amount decimal(10,2));
insert into payment values (10,60),(10,40),(11,50),(12,30);
create table refund(order_id int, amount decimal(10,2));
insert into refund values (10,10);
```
## What is still owed?
For **every order**, return `order_id` and `open`: the order amount, minus what was paid, plus what was refunded. An order without payments is fully open.
```check
@the data as shown | | (10,10.0),(11,0.0),(12,50.0),(13,20.0)
@order 10 gets a second refund | insert into refund values (10,5); | (10,15.0),(11,0.0),(12,50.0),(13,20.0)
@two equal payments are two payments | insert into payment values (12,30); | (10,10.0),(11,0.0),(12,20.0),(13,20.0)
```
### Hint
How many rows does order 10 have after you join both tables? Bring each table to one row per order *before* the join.
### Solution
```sql
select o.order_id, o.amount - coalesce(p.paid, 0) + coalesce(r.refunded, 0) as open
from orders o
left join (select order_id, sum(amount) as paid from payment group by order_id) p using (order_id)
left join (select order_id, sum(amount) as refunded from refund group by order_id) r using (order_id)
```
Each side is reduced to one row per order first, so neither join can multiply anything. This is the general rule: **aggregate to the shared grain, then join**.
### Trap
```sql
select o.order_id, o.amount - coalesce(sum(distinct p.amount), 0) + coalesce(sum(distinct r.amount), 0) as open
from orders o left join payment p using (order_id) left join refund r using (order_id)
group by o.order_id, o.amount
```
`sum(distinct …)` hides the repeated rows and gives the right numbers on the data shown. It then drops the second payment of 30, because it removes equal *amounts*, not repeated *rows*.
## Who has never ordered?
Return the `name` of every customer without an order.
```check
@the data as shown | | ('Dev',)
@a guest order without a customer | insert into orders values (14,null,15); | ('Dev',)
@a new customer | insert into customer values (5,'Eva','West'); | ('Dev',),('Eva',)
```
### Hint
What does `4 not in (1, 2, null)` return? It isn't true, and it isn't false.
### Solution
```sql
select c.name from customer c
where not exists (select 1 from orders o where o.customer_id = c.customer_id)
```
`not exists` asks a yes-or-no question about rows, so a NULL can't make the answer unknown. A left join with `where o.order_id is null` works too.
### Trap
```sql
select name from customer where customer_id not in (select customer_id from orders)
```
One guest order brings a NULL into the list. `4 not in (…, null)` is then *unknown* for everybody who isn't in the list, and the result is empty. There's no error, only a report that says every customer has ordered.
## Revenue by region that adds up
Return `region` and `revenue`. The sum over all rows must equal the sum of all orders, whatever is missing in the customer table. Show orders without a region as `unknown`.
```check
@the data as shown | | ('North',150.0),('South',100.0)
@a guest order | insert into orders values (14,null,15); | ('North',150.0),('South',100.0),('unknown',15.0)
@a customer that hasn't arrived yet, and one without a region | insert into orders values (15,99,7),(16,5,3); insert into customer values (5,'Eva',null); | ('North',150.0),('South',100.0),('unknown',10.0)
```
### Hint
There are three ways to have no region: no customer id, an id that isn't in the table, and a customer whose region is NULL. One expression covers all of them.
### Solution
```sql
select coalesce(c.region, 'unknown') as region, sum(o.amount) as revenue
from orders o left join customer c using (customer_id)
group by 1
```
A left join from the fact keeps every order. `coalesce` names what's missing, so somebody can ask about it. In production, compare the total with the orders table after each load.
### Trap
```sql
select c.region, sum(o.amount) as revenue
from orders o join customer c using (customer_id)
group by c.region
```
The inner join is right until the first order arrives before its customer. From then on, revenue is too low, and nothing in the report says so.
## Where do two systems disagree?
Finance has its own copy of the orders. Return `order_id`, `ours` and `theirs` for **every** difference: another amount, a missing order, or an amount that's NULL on one side only.
```data
create table finance(order_id int, amount decimal(10,2));
insert into finance values (10,100),(11,55),(12,80),(20,9);
```
```check
@the data as shown | | (11,50.0,55.0),(13,20.0,None),(20,None,9.0)
@finance has order 12 without an amount | update finance set amount = null where order_id = 12; | (11,50.0,55.0),(12,80.0,None),(13,20.0,None),(20,None,9.0)
@NULL on both sides isn't a difference | insert into orders values (30,1,null); insert into finance values (30,null); | (11,50.0,55.0),(13,20.0,None),(20,None,9.0)
```
### Hint
You need rows that exist on only one side, on either side. And you need a comparison that treats NULL as a value.
### Solution
```sql
select coalesce(o.order_id, f.order_id) as order_id, o.amount as ours, f.amount as theirs
from orders o full join finance f on f.order_id = o.order_id
where o.amount is distinct from f.amount
```
The full join keeps orders that only one side has. `is distinct from` compares NULL like an ordinary value. One limit: an order that exists on one side only, with a NULL amount, would stay hidden. If that can happen, also test the keys for NULL.
### Trap
```sql
select coalesce(o.order_id, f.order_id) as order_id, o.amount as ours, f.amount as theirs
from orders o full join finance f on f.order_id = o.order_id
where o.amount <> f.amount
```
`20 <> null` is unknown, so the row is filtered out. The full join found the missing orders, and the filter throws them away again. Only order 11 is left.
