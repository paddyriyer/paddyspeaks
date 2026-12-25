-- @name schema
create table dim_customer(customer_sk int primary key, customer_id text, region text);
insert into dim_customer values (0,'?','Unknown'),(1,'C1','West'),(2,'C2','West'),(3,'C1','East');
create table fact_sales(order_id text, sale_date date, customer_sk int, revenue int, cost int);
insert into fact_sales values ('O1','2026-03-01',1,1000,900),('O2','2026-03-02',2,100,20),('O2','2026-03-02',2,100,20),('O3','2026-03-02',3,300,240),('O4','2026-03-03',1,200,150),('O5','2026-03-03',0,50,40);
create table region_user(login text, region text);
insert into region_user values ('wendy','West'),('erin','East'),('cfo','West'),('cfo','East'),('cfo','Unknown');
-- @name wrong_dashboard
-- @expect [["East", 300, 1, 1, 20.0], ["Unknown", 50, 1, 1, 20.0], ["West", 1400, 2, 4, 48.8], ["Total", 1750, 4, 6, 29.6]]
create view tile as select region, sum(revenue) as revenue, count(distinct customer_id) as customers, count(*) as orders, round(avg(100.0 * (revenue - cost) / revenue), 1) as margin_pct from fact_sales join dim_customer using (customer_sk) group by 1;
select region, cast(revenue as int) as revenue, customers, orders, margin_pct from tile union all select 'Total', cast(sum(revenue) as int), cast(sum(customers) as int), cast(sum(orders) as int), round(avg(margin_pct), 1) from tile order by (region = 'Total'), region;
-- @name semantic
-- @expect [["East", 300, 1, 1, 20.0], ["Unknown", 50, 0, 1, 20.0], ["West", 1400, 2, 3, 22.1], ["Total", 1750, 2, 5, 21.7]]
create macro revenue_(r) as sum(r);
create macro margin_pct_(r, c) as round(100.0 * (sum(r) - sum(c)) / nullif(sum(r), 0), 1);
create macro customers_(id) as count(distinct id) filter (id <> '?');
create macro orders_(id) as count(distinct id);
select coalesce(region, 'Total') as region, cast(revenue_(revenue) as int) as revenue, customers_(customer_id) as customers,
       orders_(order_id) as orders, margin_pct_(revenue, cost) as margin_pct
from fact_sales join dim_customer using (customer_sk) group by rollup(region) order by grouping(region), 1;
-- @name security
-- @expect [["cfo", 1750, "East, Unknown, West"], ["erin", 300, "East"], ["wendy", 1400, "West"]]
select u.login, cast(revenue_(revenue) as int) as revenue, string_agg(distinct region, ', ' order by region) as regions from region_user u join dim_customer using (region) join fact_sales using (customer_sk) group by 1 order by 1;
-- @name wrong_security
-- @expect [["all users", 11, 3450, 1750]]
select login, count(*) as rows_seen, cast(sum(revenue) as int) as revenue_without_a_user_filter, (select cast(sum(revenue) as int) from fact_sales) as real_revenue from (select 'all users' as login, revenue from region_user join dim_customer using (region) join fact_sales using (customer_sk)) group by 1;
-- @name freshness
-- @expect [["East", "2026-03-02", "2026-03-02"], ["West", "2026-03-03", "2026-03-02"]]
select region, cast(max(sale_date) as text) as loaded_until, cast((select min(m) from (select max(sale_date) as m from fact_sales join dim_customer using (customer_sk) where region <> 'Unknown' group by region)) as text) as compare_until from fact_sales join dim_customer using (customer_sk) where region <> 'Unknown' group by 1 order by 1;
-- @name reconcile
-- @expect [["revenue on the dashboard minus the fact", 0], ["revenue without a known customer", 50]]
select 'revenue on the dashboard minus the fact' as control, cast((select sum(revenue) from fact_sales join dim_customer using (customer_sk)) - (select sum(revenue) from fact_sales) as int) as difference
union all select 'revenue without a known customer', cast(sum(revenue) as int) from fact_sales where customer_sk = 0;
