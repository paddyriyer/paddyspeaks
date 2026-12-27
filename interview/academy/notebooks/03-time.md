---
id: NB-03
title: Sessions, prices and overlaps
kind: SQL
level: Senior to Staff
minutes: 50
covers: SQL-08, SQL-10, SQL-20
summary: Sessions with a gap, the price at the time, the busiest moment and the days nobody reported.
---
Time questions fail at the edges: exactly 30 minutes, exactly at the change, exactly when one ends and the next begins.
```data
create table click(person text, ts timestamp);
insert into click values ('ana','2026-03-01 09:00'),('ana','2026-03-01 09:20'),('ana','2026-03-01 10:00'),('ben','2026-03-01 09:10');
create table price(product text, valid_from timestamp, price int);
insert into price values ('tea','2026-01-01 00:00',10),('tea','2026-03-01 12:00',12),('jam','2026-02-01 00:00',5);
create table sale(sale_id int, product text, ts timestamp);
insert into sale values (1,'tea','2026-03-01 11:59'),(2,'tea','2026-03-02 09:00'),(3,'jam','2026-02-10 09:00');
create table rental(car text, start_at timestamp, end_at timestamp);
insert into rental values ('c1','2026-03-01 08:00','2026-03-01 12:00'),('c2','2026-03-01 09:00','2026-03-01 11:00'),('c3','2026-03-01 13:00','2026-03-01 15:00');
create table reading(sensor text, day date);
insert into reading values ('s1','2026-03-01'),('s1','2026-03-02'),('s1','2026-03-04'),('s2','2026-03-01'),('s2','2026-03-02'),('s2','2026-03-03'),('s2','2026-03-04');
```
## Sessions
A new session starts when the previous click of the same person is **more than 30 minutes** ago. Return `person`, `session` (1, 2, …) and `clicks`.
```check
@the data as shown | | ('ana',1,2),('ana',2,1),('ben',1,1)
@a gap of exactly 30 minutes continues the session | insert into click values ('ben','2026-03-01 09:40'); | ('ana',1,2),('ana',2,1),('ben',1,2)
@a session over midnight | insert into click values ('ben','2026-03-01 23:50'),('ben','2026-03-02 00:10'); | ('ana',1,2),('ana',2,1),('ben',1,1),('ben',2,2)
```
### Hint
Two steps. First mark each click that starts a session, with `lag`. Then add up the marks.
### Solution
```sql
with marked as (
  select person, ts, case when ts - lag(ts) over (partition by person order by ts) <= interval 30 minutes then 0 else 1 end as starts
  from click),
numbered as (
  select person, sum(starts) over (partition by person order by ts rows unbounded preceding) as session from marked)
select person, session, count(*) as clicks from numbered group by all
```
For the first click, `lag` is NULL, the comparison is unknown, and `else 1` starts a session. That's why the condition is written for "continues" and not for "starts".
### Trap
```sql
select person, dense_rank() over (partition by person order by slot) as session, clicks
from (select person, time_bucket(interval 30 minutes, ts) as slot, count(*) as clicks from click group by all)
```
Fixed half-hour slots aren't sessions. Clicks at 09:20 and 09:40 are 20 minutes apart and land in different slots. On the first data set the result is even right.
## The price at the time of the sale
Return `sale_id` and `price`: the price that was valid when the sale happened. Keep sales that have no price yet, with NULL.
```check
@the data as shown | | (1,10),(2,12),(3,5)
@a sale at the exact moment of the change | insert into sale values (4,'tea','2026-03-01 12:00'); | (1,10),(2,12),(3,5),(4,12)
@a sale before the first price | insert into sale values (5,'jam','2026-01-15 09:00'); | (1,10),(2,12),(3,5),(5,None)
```
### Hint
For each sale: the last `valid_from` that isn't later than the sale. DuckDB has `asof join`. With `lead` you can also give each price an end.
### Solution
```sql
select s.sale_id, p.price
from sale s asof left join price p on p.product = s.product and p.valid_from <= s.ts
```
The portable version: give each price an end with `lead(valid_from)`, then left join on `ts >= valid_from and ts < valid_to`. Including the start and excluding the end puts each moment into exactly one interval.
### Trap
```sql
with p as (select *, coalesce(lead(valid_from) over (partition by product order by valid_from), timestamp '9999-01-01') as valid_to from price)
select s.sale_id, p.price from sale s left join p on p.product = s.product and s.ts between p.valid_from and p.valid_to
```
`between` includes both ends. A sale at exactly 12:00 matches the old *and* the new price, and is counted twice.
## The busiest moment
Return one row with `busiest`: the largest number of cars that were rented at the same time. A car that comes back at 11:00 is free for a rental that starts at 11:00.
```check
@the data as shown | | (2,)
@one ends as the next begins | insert into rental values ('c4','2026-03-01 11:00','2026-03-01 12:00'); | (2,)
@three really overlap | insert into rental values ('c4','2026-03-01 10:00','2026-03-01 12:00'); | (3,)
```
### Hint
Turn each rental into two events: +1 at the start and −1 at the end. What's the right order when both happen at the same time?
### Solution
```sql
with e as (select start_at as ts, 1 as change from rental union all select end_at, -1 from rental)
select max(open) as busiest from (select sum(change) over (order by ts, change rows unbounded preceding) as open from e)
```
Sorting by `change` puts the −1 first, so a returned car is free before the next one starts. The table is read twice and sorted once. That works for millions of rentals, where comparing each with each doesn't.
### Trap
```sql
select max(n) as busiest from (
  select a.car, count(*) as n from rental a join rental b on b.start_at <= a.end_at and b.end_at >= a.start_at group by a.car)
```
This counts how many rentals *touch* rental A at any time. They needn't overlap each other, and "touching" at 11:00 counts as well. The result is too high.
## The days nobody reported
Every sensor should report daily from 1 to 4 March 2026. Return `sensor` and `day` (as text) for each missing report.
```data
create table sensor(sensor text);
insert into sensor values ('s1'),('s2');
```
```check
@the data as shown | | ('s1','2026-03-03')
@a sensor that has never reported | insert into sensor values ('s3'); | ('s1','2026-03-03'),('s3','2026-03-01'),('s3','2026-03-02'),('s3','2026-03-03'),('s3','2026-03-04')
@the last days are missing | delete from reading where sensor = 's2' and day >= '2026-03-03'; | ('s1','2026-03-03'),('s2','2026-03-03'),('s2','2026-03-04')
```
### Hint
What's missing can't be found in the table of what's there. First build the list of what *should* exist.
### Solution
```sql
with expected as (
  select s.sensor, cast(d as date) as day
  from sensor s cross join generate_series(date '2026-03-01', date '2026-03-04', interval 1 day) t(d))
select sensor, strftime(day, '%Y-%m-%d') as day from expected e
where not exists (select 1 from reading r where r.sensor = e.sensor and r.day = e.day)
```
Sensors times days gives the complete list. The sensors come from the sensor table and not from the readings, or a silent one would never be noticed.
### Trap
```sql
with g as (select sensor, day, lead(day) over (partition by sensor order by day) as next_day from reading)
select sensor, strftime(d, '%Y-%m-%d') as day
from g, lateral (select unnest(generate_series(day + 1, next_day - 1, interval 1 day)) as d)
```
`lead` finds gaps *between* two reports. It misses a sensor that has stopped, and one that never started. Those are the two cases that matter most.
