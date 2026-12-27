---
id: NB-04
title: History and loads you can repeat
kind: SQL
level: Senior to Staff
minutes: 55
covers: SQL-11, SQL-18, SQL-19, DM-07
summary: Build a Type 2 history, join facts to it, and write two loads that give the same result when they run twice.
---
In this notebook some answers change tables. The checks run your statements **twice**, because in production that will happen.
```data
create table change_log(customer text, changed_at date, city text);
insert into change_log values ('ana','2026-01-01','Rome'),('ana','2026-02-01','Rome'),('ana','2026-03-01','Oslo'),('ben','2026-01-15','Bern');
create table orders(order_id int, customer text, ordered_on date, amount int);
insert into orders values (1,'ana','2026-02-10',10),(2,'ana','2026-03-01',20),(3,'ben','2026-02-01',30);
create table target(id int primary key, name text, version int);
insert into target values (1,'old one',1),(2,'two',5);
create table incoming(id int, name text, version int);
insert into incoming values (1,'new one',2),(3,'three',1);
create table event(event_id int, day date, amount int, loaded_on date);
insert into event values (1,'2026-03-01',10,'2026-03-01'),(2,'2026-03-02',20,'2026-03-02'),(3,'2026-03-01',5,'2026-03-03'),(4,'2026-03-03',7,'2026-03-03');
create table daily(day date primary key, total int);
insert into daily values ('2026-03-01',10),('2026-03-02',20);
```
## From a change log to versions
Return `customer`, `city`, `valid_from`, `valid_to` (dates as text). Start a new version **only when the city changes**. The end is exclusive, and the current version ends on `9999-12-31`.
```check
@the data as shown | | ('ana','Oslo','2026-03-01','9999-12-31'),('ana','Rome','2026-01-01','2026-03-01'),('ben','Bern','2026-01-15','9999-12-31')
@somebody moves back | insert into change_log values ('ana','2026-04-01','Rome'); | ('ana','Oslo','2026-03-01','2026-04-01'),('ana','Rome','2026-01-01','2026-03-01'),('ana','Rome','2026-04-01','9999-12-31'),('ben','Bern','2026-01-15','9999-12-31')
@a city becomes unknown | insert into change_log values ('ben','2026-02-15',null); | ('ana','Oslo','2026-03-01','9999-12-31'),('ana','Rome','2026-01-01','2026-03-01'),('ben','Bern','2026-01-15','2026-02-15'),('ben',None,'2026-02-15','9999-12-31')
```
### Hint
Two window functions, one after the other. `lag` removes rows that change nothing. Only then does `lead` find the end.
### Solution
```sql
with changes as (
  select * from change_log
  window w as (partition by customer order by changed_at)
  qualify row_number() over w = 1 or city is distinct from lag(city) over w)
select customer, city, strftime(changed_at, '%Y-%m-%d') as valid_from,
       coalesce(strftime(lead(changed_at) over (partition by customer order by changed_at), '%Y-%m-%d'), '9999-12-31') as valid_to
from changes
```
`is distinct from` notices a change to or from NULL. The row number keeps the first row even if its city is NULL.
### Trap
```sql
select customer, city, strftime(min(changed_at), '%Y-%m-%d') as valid_from,
       coalesce(strftime(lead(min(changed_at)) over (partition by customer order by min(changed_at)), '%Y-%m-%d'), '9999-12-31') as valid_to
from change_log group by customer, city
```
Grouping by city merges both stays in Rome into one. After somebody moves back, history says they've lived in Oslo since March.
## The city at the time of the order
Return `city` and `amount`: the sum of orders by the city in which the customer lived **on the day of the order**. Orders without a version belong to `unknown`.
```data
create table version(customer text, city text, valid_from date, valid_to date);
insert into version values ('ana','Rome','2026-01-01','2026-03-01'),('ana','Oslo','2026-03-01','9999-12-31'),('ben','Bern','2026-01-15','9999-12-31');
```
```check
@the data as shown | | ('Bern',30),('Oslo',20),('Rome',10)
@an order before the first version | insert into orders values (4,'ben','2026-01-02',5); | ('Bern',30),('Oslo',20),('Rome',10),('unknown',5)
```
### Hint
Order 2 was placed on the day of the move. Which of the two versions contains 1 March?
### Solution
```sql
select coalesce(v.city, 'unknown') as city, sum(o.amount) as amount
from orders o left join version v on v.customer = o.customer and o.ordered_on >= v.valid_from and o.ordered_on < v.valid_to
group by 1
```
Start included, end excluded: each day belongs to exactly one version. In a warehouse you do this once while loading, and store the version's key in the fact.
### Trap
```sql
select v.city, sum(o.amount) as amount from orders o join version v on v.customer = o.customer and v.valid_to = date '9999-12-31' group by 1
```
This is today's city for all orders. It's a valid answer to a different question ("customers by where they live now") and rewrites history at each move.
## A merge that can run twice
Write one or more statements that bring `incoming` into `target`. New ids are inserted. Existing ones are changed **only if the incoming version is higher**. The result has to be the same after a second run.
```after
select id, name, version from target
```
```check
@the data as shown | | (1,'new one',2),(2,'two',5),(3,'three',1)
@an old version arrives late | insert into incoming values (2,'stale',4); | (1,'new one',2),(2,'two',5),(3,'three',1)
@the same id twice in one delivery | insert into incoming values (1,'newest',3); | (1,'newest',3),(2,'two',5),(3,'three',1)
```
### Hint
Two problems are independent of each other: the delivery may contain an id twice, and it may be older than what you have.
### Solution
```sql
merge into target t
using (select * from incoming qualify row_number() over (partition by id order by version desc) = 1) s
on t.id = s.id
when matched and s.version > t.version then update set name = s.name, version = s.version
when not matched then insert values (s.id, s.name, s.version)
```
The source is reduced to one row per id first. The version test makes a repeat, or an old file, change nothing.
### Trap
```sql
insert or replace into target select id, name, version from incoming
```
The last writer wins, whatever its age. A delivery from yesterday that's loaded again today brings back old values.
## Late rows change old days
`daily` holds a total per day. Rows with `loaded_on = '2026-03-03'` have just arrived. Write statements that bring `daily` up to date **without calculating every day again**. Running them twice must change nothing.
```after
select strftime(day, '%Y-%m-%d'), total from daily
```
```check
@the data as shown | | ('2026-03-01',15),('2026-03-02',20),('2026-03-03',7)
@days that aren't affected stay untouched | update daily set total = 999 where day = '2026-03-02'; | ('2026-03-01',15),('2026-03-02',999),('2026-03-03',7)
@a correction for a day that's older still | insert into event values (5,'2026-02-20',3,'2026-03-03'); | ('2026-02-20',3),('2026-03-01',15),('2026-03-02',20),('2026-03-03',7)
```
### Hint
Which days do the new rows belong to? Calculate those days completely, from all their events, and replace them.
### Solution
```sql
insert or replace into daily
select day, sum(amount) from event
where day in (select day from event where loaded_on = '2026-03-03')
group by day
```
The arrival date decides *which days* to calculate. The calculation then uses all events of these days. Since each day is replaced as a whole, a repeat gives the same number.
### Trap
```sql
insert into daily select day, sum(amount) from event where loaded_on = '2026-03-03' group by day
on conflict (day) do update set total = daily.total + excluded.total
```
Adding only the new rows is right exactly once. After a retry, each new amount is counted twice, and no later check of the job's status will tell you.
