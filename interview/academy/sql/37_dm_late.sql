-- @name schema
create table dim_customer(customer_sk int, customer_id text, region text, valid_from date, valid_to date, inferred boolean);
insert into dim_customer values (1,'C1','West','2026-01-01','2026-03-10',false),(2,'C1','East','2026-03-10','9999-12-31',false);
create table sale(sale_id int, customer_id text, sale_date date, loaded_on date, amount int);
insert into sale values (1,'C1','2026-03-02','2026-03-02',100),(2,'C9','2026-03-12','2026-03-12',25),(3,'C1','2026-03-05','2026-03-20',40),(4,'C9','2026-03-16','2026-03-16',15);
-- @name wrong_inner_join
-- @expect [[140, 180]]
select cast(sum(amount) as int) as reported, (select cast(sum(amount) as int) from sale) as sold from sale s join dim_customer d on d.customer_id = s.customer_id and sale_date >= valid_from and sale_date < valid_to;
-- @name inferred
-- @expect [["Unknown", 40], ["West", 140]]
insert into dim_customer select 3, customer_id, 'Unknown', date '1900-01-01', date '9999-12-31', true from (select distinct customer_id from sale where customer_id not in (select customer_id from dim_customer));
create table fact_sale as select sale_id, customer_sk, sale_date, amount from sale s join dim_customer d on d.customer_id = s.customer_id and sale_date >= valid_from and sale_date < valid_to;
select region, cast(sum(amount) as int) as sales from fact_sale join dim_customer using (customer_sk) group by 1 order by 1;
-- @name wrong_new_version
-- @expect [["South", 15], ["Unknown", 25]]
create table dim_wrong as select customer_sk, customer_id, region, valid_from, case when customer_sk = 3 then date '2026-03-14' else valid_to end as valid_to from dim_customer union all select 4, 'C9', 'South', date '2026-03-14', date '9999-12-31';
select region, cast(sum(amount) as int) as sales from sale s join dim_wrong d on d.customer_id = s.customer_id and sale_date >= valid_from and sale_date < valid_to where s.customer_id = 'C9' group by 1 order by 1;
-- @name enriched
-- @expect [["South", 40], ["West", 140]]
update dim_customer set region = 'South', inferred = false where customer_sk = 3 and inferred;
select region, cast(sum(amount) as int) as sales from fact_sale join dim_customer using (customer_sk) group by 1 order by 1;
-- @name late_fact
-- @expect [["current row", "East"], ["row valid on the sale date", "West"]]
select 'current row' as lookup, d.region from sale s join dim_customer d using (customer_id) where sale_id = 3 and valid_to = date '9999-12-31'
union all select 'row valid on the sale date', d.region from sale s join dim_customer d on d.customer_id = s.customer_id and sale_date >= valid_from and sale_date < valid_to where sale_id = 3;
-- @name late_dimension
-- @expect [[3, 1, 2, 40]]
update dim_customer set valid_to = '2026-03-04' where customer_sk = 1;
update dim_customer set valid_from = '2026-03-04' where customer_sk = 2;
create table to_fix as
select f.sale_id, f.customer_sk as old_sk, d.customer_sk as new_sk, f.amount
from fact_sale f join sale s using (sale_id)
join dim_customer d on d.customer_id = s.customer_id and f.sale_date >= d.valid_from and f.sale_date < d.valid_to
where f.customer_sk <> d.customer_sk;
select * from to_fix order by 1;
-- @name after_fix
-- @expect [["East", 40], ["South", 40], ["West", 100]]
update fact_sale f set customer_sk = new_sk from to_fix x where x.sale_id = f.sale_id;
select region, cast(sum(amount) as int) as sales from fact_sale join dim_customer using (customer_sk) group by 1 order by 1;
