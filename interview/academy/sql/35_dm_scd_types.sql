-- @name schema
create table dim_customer(customer_sk int primary key, customer_id text, region text, valid_from date, valid_to date, first_region text, previous_region text, current_region text);
insert into dim_customer values (1,'C1','West','2026-01-01','2026-02-10','West','North','East'),(2,'C1','North','2026-02-10','2026-03-10','West','North','East'),(3,'C1','East','2026-03-10','9999-12-31','West','North','East'),(4,'C2','West','2026-01-01','9999-12-31','West',null,'West');
create table sale(sale_id int, sale_date date, customer_sk int, amount int);
insert into sale values (1,'2026-01-20',1,100),(2,'2026-02-20',2,40),(3,'2026-03-15',3,60),(4,'2026-03-16',4,70);
-- @name three_answers
-- @expect [["East", 60, 200, 0], ["North", 40, 0, 0], ["West", 170, 70, 270]]
select region, cast(coalesce(sum(amount) filter (kind = 'was'), 0) as int) as region_at_the_sale, cast(coalesce(sum(amount) filter (kind = 'is'), 0) as int) as region_today, cast(coalesce(sum(amount) filter (kind = 'first'), 0) as int) as first_region
from (select 'was' as kind, region, amount from sale join dim_customer using (customer_sk) union all select 'is', current_region, amount from sale join dim_customer using (customer_sk) union all select 'first', first_region, amount from sale join dim_customer using (customer_sk)) group by 1 order by 1;
-- @name dim
-- @expect [[1, "C1", "West", "2026-01-01", "2026-02-10", "West", "North", "East"], [2, "C1", "North", "2026-02-10", "2026-03-10", "West", "North", "East"], [3, "C1", "East", "2026-03-10", "9999-12-31", "West", "North", "East"], [4, "C2", "West", "2026-01-01", "9999-12-31", "West", null, "West"]]
select customer_sk, customer_id, region, cast(valid_from as text) as valid_from, cast(valid_to as text) as valid_to, first_region, previous_region, current_region from dim_customer order by 1;
-- @name wrong_current_filter
-- @expect [[130, 270]]
select cast(sum(amount) as int) as only_current_versions, (select cast(sum(amount) as int) from sale) as all_sales from sale join dim_customer using (customer_sk) where valid_to = date '9999-12-31';
-- @name wrong_count
-- @expect [[4, 2]]
select count(distinct customer_sk) as versions_counted, count(distinct customer_id) as customers from sale join dim_customer using (customer_sk);
-- @name previous
-- @expect [["North", 200], ["West", 70]]
select coalesce(previous_region, region) as region_before_the_last_change, cast(sum(amount) as int) as sales from sale join dim_customer using (customer_sk) group by 1 order by 1;
