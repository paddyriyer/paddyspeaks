-- @name schema
create table sale(country text, city text, customer int, amount int, cost int);
insert into sale values ('AT','Wien',1,100,60),('AT','Graz',2,50,20),('AT',null,1,30,30),('BR','Recife',3,80,40),('BR','Recife',1,40,10);
-- @name wrong_rollup
-- @expect [["AT", "Graz", 50], ["AT", "Wien", 100], ["AT", "all", 30], ["AT", "all", 180], ["BR", "Recife", 120], ["BR", "all", 120], ["all", "all", 300]]
select coalesce(country,'all') as country, coalesce(city,'all') as city, sum(amount) as amount from sale group by rollup(country, city) order by country, city, amount;
-- @name rollup
-- @expect [["AT", "Graz", 50, 1, 60.0], ["AT", "Wien", 100, 1, 40.0], ["AT", "unknown", 30, 1, 0.0], ["AT", "all cities", 180, 2, 38.9], ["BR", "Recife", 120, 2, 58.3], ["BR", "all cities", 120, 2, 58.3], ["all countries", "all cities", 300, 3, 46.7]]
select case when grouping(country) = 1 then 'all countries' else country end as country,
       case when grouping(city) = 1 then 'all cities' else coalesce(city, 'unknown') end as city,
       sum(amount) as amount, count(distinct customer) as customers, round(100.0 * (sum(amount) - sum(cost)) / sum(amount), 1) as margin
from sale group by rollup(country, city) order by grouping(country), 1, grouping(city), 2;
-- @name wrong_sum_of_rollup
-- @expect [[900, 300]]
with r as (select country, city, sum(amount) as amount from sale group by rollup(country, city)) select sum(amount) as total_from_rollup, (select sum(amount) from sale) as total_from_sales from r;
-- @name wrong_added_up
-- @expect [[4, 48.6]]
with c as (select country, count(distinct customer) as customers, 100.0 * (sum(amount) - sum(cost)) / sum(amount) as margin from sale group by country)
select sum(customers) as customers_added, round(avg(margin), 1) as margin_averaged from c;
-- @name how_many_sets
-- @expect [["rollup(a, b, c)", 4], ["cube(a, b, c)", 8]]
select 'rollup(a, b, c)' as clause, count(distinct (a, b, c)) as sets from (select grouping(a) a, grouping(b) b, grouping(c) c from (select 1 a, 1 b, 1 c) group by rollup(a, b, c))
union all select 'cube(a, b, c)', count(distinct (a, b, c)) from (select grouping(a) a, grouping(b) b, grouping(c) c from (select 1 a, 1 b, 1 c) group by cube(a, b, c)) order by sets;
