-- @name schema
create table line(line_id text, order_id text, customer_id text, region text, order_date date, amount decimal(12,2));
insert into line values ('L1','O1','C1','West','2026-03-01',100),('L2','O2','C1','East','2026-03-10',50),('L3','O2','C1','East','2026-03-10',30),('L4','O3','C2','West','2026-03-12',70),('L5','O4','C9','Unknown','2026-03-12',25);
create table refund(refund_id text, line_id text, refund_date date, amount decimal(12,2));
insert into refund values ('R1','L1','2026-03-05',10),('R2','L1','2026-04-02',10),('R3','L4','2026-03-20',70);
create table category_bridge(line_id text, category text, weight decimal(5,4));
insert into category_bridge values ('L1','Audio',1),('L2','Home',1),('L3','Home',1),('L4','Home',0.6),('L4','Gift',0.4),('L5','Audio',1);
-- @name refunds_by_refund_date_activity_view
-- @expect [["2026-03",275.0,80.0,195.0],["2026-04",0.0,10.0,-10.0]]
with s as (select strftime(order_date,'%Y-%m') m, sum(amount) v from line group by 1), r as (select strftime(refund_date,'%Y-%m') m, sum(amount) v from refund group by 1)
select m, coalesce(s.v,0), coalesce(r.v,0), coalesce(s.v,0)-coalesce(r.v,0) from s full join r using(m) order by 1;
-- @name refunds_by_order_date_cohort_view
-- @expect [["2026-03",275.0,90.0,185.0]]
with r as (select line_id, sum(amount) v from refund group by 1)
select strftime(order_date,'%Y-%m'), sum(amount), sum(coalesce(v,0)), sum(amount-coalesce(v,0)) from line left join r using(line_id) group by 1;
-- @name wrong_average_of_averages
-- @expect [[63.33]]
with r as (select region, sum(amount)/count(distinct order_id) aov from line group by 1) select round(avg(aov),2) from r;
-- @name correct_aov_ratio_of_sums
-- @expect [[68.75]]
select round(sum(amount)/count(distinct order_id),2) from line;
-- @name wrong_sum_of_distinct_customers
-- @expect [[4]]
select cast(sum(n) as int) from (select region, count(distinct customer_id) n from line group by 1);
-- @name correct_distinct_customers
-- @expect [[3]]
select count(distinct customer_id) from line;
-- @name wrong_category_join_without_weight
-- @expect [[345.0]]
select sum(amount) from line join category_bridge using(line_id);
-- @name correct_category_allocation
-- @expect [["Audio",125.0],["Gift",28.0],["Home",122.0]]
select category, sum(amount*weight) from line join category_bridge using(line_id) group by 1 order by 1;
-- @name assert_bridge_weights_sum_to_one
-- @expect []
select line_id from category_bridge group by 1 having sum(weight)<>1;
-- @name wrong_filter_turns_left_join_into_inner
-- @expect [[170.0]]
select sum(distinct l.amount) from line l left join refund r using(line_id) where r.refund_date>=date '2026-01-01';
