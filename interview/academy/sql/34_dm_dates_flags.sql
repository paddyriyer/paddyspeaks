-- @name schema
create table dim_date(date_key int primary key, d date, month text, fiscal_quarter_2025 text, fiscal_quarter_2026 text);
insert into dim_date select cast(strftime(d, '%Y%m%d') as int), d::date, strftime(d, '%Y-%m'), 'Q' || quarter(d::date), 'Q' || quarter((d - interval 2 month)::date)
from generate_series(date '2026-01-01', date '2026-06-30', interval 1 day) t(d);
insert into dim_date values (0, null, 'not yet', 'not yet', 'not yet');
create table fact_order(order_number text, order_date_key int, ship_date_key int, gift boolean, express boolean, channel text, amount int);
insert into fact_order values ('N1',20260227,20260302,false,false,'web',100),('N2',20260305,20260306,true,false,'web',200),('N3',20260330,null,false,true,'app',50),('N4',20260331,20260402,false,false,'web',70);
-- @name wrong_one_date
-- @expect [["one date table for both keys", 200], ["all orders, inner join on the ship date", 370], ["all orders", 420]]
select 'one date table for both keys' as model, cast(sum(amount) as int) as march from fact_order join dim_date on date_key = order_date_key and date_key between 20260301 and 20260331 where ship_date_key between 20260301 and 20260331
union all select 'all orders, inner join on the ship date', cast(sum(amount) as int) from fact_order join dim_date on date_key = ship_date_key
union all select 'all orders', cast(sum(amount) as int) from fact_order order by 2;
-- @name roles
-- @expect [["2026-02", 100, null], ["2026-03", 320, 300], ["2026-04", null, 70], ["not yet", null, 50]]
with o as (select month, sum(amount) as ordered from fact_order join dim_date on date_key = order_date_key group by 1),
     s as (select month, sum(amount) as shipped from fact_order join dim_date on date_key = coalesce(ship_date_key, 0) group by 1)
select month, cast(ordered as int) as ordered, cast(shipped as int) as shipped from o full join s using (month) order by 1;
-- @name fiscal
-- @expect [["2026-02", "Q1", "Q4", 100], ["2026-03", "Q1", "Q1", 320]]
select month, fiscal_quarter_2025 as old_calendar, fiscal_quarter_2026 as new_calendar, cast(sum(amount) as int) as ordered from fact_order join dim_date on date_key = order_date_key group by all order by 1;
-- @name junk
-- @expect [[1, false, true, "app"], [2, false, false, "web"], [3, true, false, "web"]]
create table dim_order_flags as select row_number() over (order by channel, gift, express) as flags_key, * from (select distinct gift, express, channel from fact_order);
select * from dim_order_flags order by 1;
-- @name degenerate
-- @expect [[4, 4, 3]]
select count(*) as fact_rows, count(distinct order_number) as rows_a_dim_order_would_have, (select count(*) from dim_order_flags) as flag_rows from fact_order;
