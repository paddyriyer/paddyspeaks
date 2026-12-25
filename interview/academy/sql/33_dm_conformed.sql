-- @name schema
create table sales(sale_date date, city text, amount int);
insert into sales values ('2026-01-05','Denver',100),('2026-01-12','Denver',150),('2026-01-20','Reno',50),('2026-01-08','Osaka',80);
create table city_region(city text primary key, region text);
insert into city_region values ('Denver','West'),('Reno','West'),('Osaka','Asia');
create table budget(month text, region_code text, budget int);
insert into budget values ('2026-01','WEST',320),('2026-01','APAC',100),('2026-01','NORTH',40);
create table region(region text primary key, budget_code text unique);
insert into region values ('West','WEST'),('Asia','APAC'),('North','NORTH');
-- @name wrong_join_detail
-- @expect [["West", 300, 960]]
select region, cast(sum(amount) as int) as sales, cast(sum(budget) as int) as budget
from sales join city_region using (city) join budget on region_code = upper(region) and month = strftime(sale_date, '%Y-%m') group by 1 order by 1;
-- @name conformance_check
-- @expect [["budget code without a region name", "APAC, NORTH"], ["region name without a budget code", "ASIA"]]
select 'budget code without a region name' as test, string_agg(region_code, ', ' order by region_code) as members from budget where region_code not in (select upper(region) from city_region)
union all select 'region name without a budget code', string_agg(distinct upper(region), ', ') from city_region where upper(region) not in (select region_code from budget);
-- @name correct
-- @expect [["Asia", "2026-01", 80, 100], ["North", "2026-01", 0, 40], ["West", "2026-01", 300, 320]]
with s as (select region, strftime(sale_date, '%Y-%m') as month, sum(amount) as sales from sales join city_region using (city) group by all),
     b as (select r.region, month, sum(budget) as budget from budget join region r on r.budget_code = region_code group by all)
select region, month, cast(coalesce(sales, 0) as int) as sales, cast(coalesce(budget, 0) as int) as budget from s full join b using (region, month) order by 1;
-- @name totals
-- @expect [["sales", 380, 380], ["budget", 460, 460]]
with s as (select region, sum(amount) as sales from sales join city_region using (city) group by 1), b as (select r.region, sum(budget) as budget from budget join region r on r.budget_code = region_code group by 1),
report as (select coalesce(sales, 0) as sales, coalesce(budget, 0) as budget from s full join b using (region))
select 'sales' as measure, cast(sum(sales) as int) as report, (select cast(sum(amount) as int) from sales) as source from report
union all select 'budget', cast(sum(budget) as int), (select cast(sum(budget) as int) from budget) from report;
