-- Shared teaching dataset. Small on purpose: every number can be checked by hand.
-- @name schema
create table dim_customer(customer_sk int primary key, customer_id text, region text, valid_from date, valid_to date, is_current boolean);
insert into dim_customer values
 (0,'UNKNOWN','Unknown','1900-01-01','9999-12-31',true),
 (1,'C1','West','2025-01-01','2026-03-10',false),
 (2,'C1','East','2026-03-10','9999-12-31',true),
 (3,'C2','West','2025-01-01','9999-12-31',true);
create table order_line(order_line_id text primary key, order_id text, customer_id text, order_date date, amount decimal(12,2));
insert into order_line values
 ('L1','O1','C1','2026-03-01',100.00),('L2','O2','C1','2026-03-10',50.00),
 ('L3','O2','C1','2026-03-10',30.00),('L4','O3','C2','2026-03-12',70.00),('L5','O4','C9','2026-03-12',25.00);
create table shipment_line(shipment_id text, order_line_id text, ship_date date, qty int);
insert into shipment_line values ('S1','L1','2026-03-02',1),('S2','L1','2026-03-04',1),('S3','L2','2026-03-11',1),('S4','L4','2026-03-13',1);
create table refund_line(refund_id text, order_line_id text, refund_date date, refund_amount decimal(12,2));
insert into refund_line values ('R1','L1','2026-03-05',10.00),('R2','L1','2026-04-02',10.00),('R3','L4','2026-03-20',70.00);
-- @name intermediate_rows_for_L1
-- @expect [["L1","S1","R1",100.0,10.0],["L1","S1","R2",100.0,10.0],["L1","S2","R1",100.0,10.0],["L1","S2","R2",100.0,10.0]]
select o.order_line_id, s.shipment_id, r.refund_id, o.amount, r.refund_amount
from order_line o join shipment_line s using(order_line_id) join refund_line r using(order_line_id)
where o.order_line_id='L1' order by 2,3;
-- @name wrong_100_becomes_400
-- @expect [[400.0,40.0]]
select sum(o.amount), sum(r.refund_amount) from order_line o join shipment_line s using(order_line_id) join refund_line r using(order_line_id) where o.order_line_id='L1';
-- @name wrong_sum_distinct_refunds
-- @expect [[100.0,10.0]]
select sum(distinct o.amount), sum(distinct r.refund_amount) from order_line o join shipment_line s using(order_line_id) join refund_line r using(order_line_id) where o.order_line_id='L1';
-- @name wrong_inner_join_loses_lines
-- @expect [[470.0,110.0,2]]
select sum(o.amount), sum(r.refund_amount), count(distinct o.order_line_id) from order_line o join shipment_line s using(order_line_id) join refund_line r using(order_line_id);
-- @name correct_grain_aware
-- @expect [["L1",100.0,20.0,2],["L2",50.0,0.0,1],["L3",30.0,0.0,0],["L4",70.0,70.0,1],["L5",25.0,0.0,0]]
with s as (select order_line_id, sum(qty) qty from shipment_line group by 1), r as (select order_line_id, sum(refund_amount) refunded from refund_line group by 1)
select o.order_line_id, o.amount, coalesce(r.refunded,0), coalesce(s.qty,0) from order_line o left join s using(order_line_id) left join r using(order_line_id) order by 1;
-- @name correct_totals
-- @expect [[275.0,90.0,185.0]]
with r as (select order_line_id, sum(refund_amount) refunded from refund_line group by 1)
select sum(amount), sum(coalesce(refunded,0)), sum(amount-coalesce(refunded,0)) from order_line left join r using(order_line_id);
