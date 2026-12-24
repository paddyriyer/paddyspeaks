-- Uses the dataset in 01; the header repeats it so that this file runs alone.
-- @name schema
create table dim_customer(customer_sk int, customer_id text, region text, valid_from date, valid_to date, is_current boolean);
insert into dim_customer values (0,'UNKNOWN','Unknown','1900-01-01','9999-12-31',true),(1,'C1','West','2025-01-01','2026-03-10',false),(2,'C1','East','2026-03-10','9999-12-31',true),(3,'C2','West','2025-01-01','9999-12-31',true);
create table order_line(order_line_id text, customer_id text, order_date date, amount decimal(12,2));
insert into order_line values ('L1','C1','2026-03-01',100),('L2','C1','2026-03-10',50),('L3','C1','2026-03-10',30),('L4','C2','2026-03-12',70),('L5','C9','2026-03-12',25);
-- @name wrong_between_double_counts_boundary
-- @expect [["East",80.0],["West",250.0]]
select c.region, sum(o.amount) from order_line o join dim_customer c on c.customer_id=o.customer_id and o.order_date between c.valid_from and c.valid_to group by 1 order by 1;
-- @name correct_historical_region
-- @expect [["East",80.0],["Unknown",25.0],["West",170.0]]
select coalesce(c.region,'Unknown'), sum(o.amount) from order_line o left join dim_customer c on c.customer_id=o.customer_id and o.order_date>=c.valid_from and o.order_date<c.valid_to group by 1 order by 1;
-- @name correct_current_region
-- @expect [["East",180.0],["Unknown",25.0],["West",70.0]]
select coalesce(c.region,'Unknown'), sum(o.amount) from order_line o left join dim_customer c on c.customer_id=o.customer_id and c.is_current group by 1 order by 1;
-- @name assert_no_overlaps
-- @expect []
select a.customer_id from dim_customer a join dim_customer b on a.customer_id=b.customer_id and a.customer_sk<b.customer_sk and a.valid_from<b.valid_to and b.valid_from<a.valid_to;
-- @name inject_overlap_and_detect
-- @expect [["C2",3,4]]
insert into dim_customer values (4,'C2','North','2026-03-01','9999-12-31',true);
select a.customer_id, a.customer_sk, b.customer_sk from dim_customer a join dim_customer b on a.customer_id=b.customer_id and a.customer_sk<b.customer_sk and a.valid_from<b.valid_to and b.valid_from<a.valid_to;
-- @name overlap_inflates_total
-- @expect [[345.0]]
select sum(o.amount) from order_line o left join dim_customer c on c.customer_id=o.customer_id and o.order_date>=c.valid_from and o.order_date<c.valid_to;
