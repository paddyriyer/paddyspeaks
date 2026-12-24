-- The corrected DM-01 model. Each process keeps its own fact at its own grain; the dimensions are conformed.
-- @name schema
create table dim_date(date_key int primary key, full_date date not null, fiscal_period_v1 text not null, fiscal_period_v2 text not null);
insert into dim_date values (20260301,'2026-03-01','FY26-P02','FY26-P03'),(20260305,'2026-03-05','FY26-P02','FY26-P03'),(20260310,'2026-03-10','FY26-P03','FY26-P03'),(20260402,'2026-04-02','FY26-P03','FY26-P04');
create table dim_customer(customer_sk int primary key, customer_id text not null, region text not null, valid_from date not null, valid_to date not null, is_inferred boolean not null, check(valid_from<valid_to));
insert into dim_customer values (1,'C1','West','2025-01-01','2026-03-10',false),(2,'C1','East','2026-03-10','9999-12-31',false);
create table fact_sales_line(order_line_id text primary key, order_id text not null, order_date_key int not null references dim_date, customer_sk int not null references dim_customer, gross_amount decimal(12,2) not null);
create table fact_refund_line(refund_id text primary key, order_line_id text not null, refund_date_key int not null references dim_date, sale_customer_sk int not null references dim_customer, refund_amount decimal(12,2) not null);
insert into fact_sales_line values ('L1','O1',20260301,1,100),('L2','O2',20260310,2,50);
insert into fact_refund_line values ('R1','L1',20260305,1,10),('R2','L1',20260402,1,10);
-- @name late_arriving_dimension_inferred_member
-- @expect [["Unknown",25.0]]
insert into dim_customer values (3,'C9','Unknown','1900-01-01','9999-12-31',true);
insert into fact_sales_line values ('L5','O4',20260310,3,25);
select region, sum(gross_amount) from fact_sales_line join dim_customer using(customer_sk) where is_inferred group by 1;
-- @name inferred_member_enriched_in_place_no_fact_update
-- @expect [["North",25.0]]
update dim_customer set region='North', is_inferred=false where customer_sk=3;
select region, sum(gross_amount) from fact_sales_line join dim_customer using(customer_sk) where customer_sk=3 group by 1;
-- @name drill_across_two_facts_by_region
-- @expect [["East",50.0,0.0],["North",25.0,0.0],["West",100.0,20.0]]
with s as (select region, sum(gross_amount) v from fact_sales_line join dim_customer using(customer_sk) group by 1),
     r as (select region, sum(refund_amount) v from fact_refund_line join dim_customer on customer_sk=sale_customer_sk group by 1)
select region, coalesce(s.v,0), coalesce(r.v,0) from s full join r using(region) order by 1;
-- @name same_facts_under_two_fiscal_calendars
-- @expect [["FY26-P02",100.0,0.0],["FY26-P03",75.0,175.0]]
select p, cast(sum(a) as double), cast(sum(b) as double) from (select fiscal_period_v1 p, gross_amount a, 0 b from fact_sales_line join dim_date on date_key=order_date_key union all select fiscal_period_v2, 0, gross_amount from fact_sales_line join dim_date on date_key=order_date_key) group by 1 order by 1;
