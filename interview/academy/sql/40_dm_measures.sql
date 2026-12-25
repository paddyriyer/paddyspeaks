-- @name schema
create table traffic(week int, device text, visits int, orders int, revenue int);
insert into traffic values (1,'mobile',100,10,500),(1,'desktop',900,270,27000),(2,'mobile',900,108,5400),(2,'desktop',100,32,3200);
create table visitor(d date, customer text);
insert into visitor values ('2026-03-01','a'),('2026-03-01','b'),('2026-03-02','a'),('2026-03-02','c'),('2026-03-03','a');
-- @name conversion
-- @expect [["all", 28.0, 14.0], ["desktop", 30.0, 32.0], ["mobile", 10.0, 12.0]]
select coalesce(device, 'all') as device,
       round(100.0 * sum(orders) filter (week = 1) / sum(visits) filter (week = 1), 1) as week_1,
       round(100.0 * sum(orders) filter (week = 2) / sum(visits) filter (week = 2), 1) as week_2
from traffic group by rollup(device) order by 1;
-- @name wrong_average_of_rates
-- @expect [[1, 20.0, 28.0], [2, 22.0, 14.0]]
select week, round(avg(100.0 * orders / visits), 1) as average_of_rates, round(100.0 * sum(orders) / sum(visits), 1) as rate_of_sums from traffic group by 1 order by 1;
-- @name mix
-- @expect [[2.0, -16.0, -14.0]]
with t as (select device, max(visits) filter (week = 1) / 1000.0 as share1, max(visits) filter (week = 2) / 1000.0 as share2, max(orders / visits) filter (week = 1) as rate1, max(orders / visits) filter (week = 2) as rate2 from traffic group by 1)
select round(100 * sum(share1 * (rate2 - rate1)), 1) as rate_effect, round(100 * sum((share2 - share1) * rate2), 1) as mix_effect, round(100 * sum(share2 * rate2 - share1 * rate1), 1) as change from t;
-- @name distinct_customers
-- @expect [[5, 3]]
select (select cast(sum(n) as int) from (select count(distinct customer) as n from visitor group by d)) as sum_of_days, count(distinct customer) as real_customers from visitor;
-- @name mergeable
-- @expect [[3]]
create table daily as select d, list(distinct customer) as customer_set from visitor group by 1;
select len(list_distinct(flatten(list(customer_set)))) as merged_from_days from daily;
