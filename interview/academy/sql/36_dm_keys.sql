-- @name schema
create table sale(sale_id int primary key, source text, source_customer_id text, amount int);
insert into sale values (1,'shop','17',100),(2,'shop','42',50),(3,'crm','17',30),(4,'crm','88',20);
create table customer_key(source text, source_customer_id text, customer_key int, primary key(source, source_customer_id));
insert into customer_key values ('shop','17',1),('shop','42',2),('crm','17',3),('crm','88',4);
-- @name wrong_natural_key
-- @expect [["17", 2, 130], ["42", 1, 50], ["88", 1, 20]]
select source_customer_id, count(distinct source) as people, cast(sum(amount) as int) as sales from sale group by 1 order by 1;
-- @name surrogate
-- @expect [[1, "shop 17", 100], [2, "shop 42", 50], [3, "crm 17", 30], [4, "crm 88", 20]]
select customer_key, string_agg(source || ' ' || source_customer_id, ', ') as known_as, cast(sum(amount) as int) as sales from sale join customer_key using (source, source_customer_id) group by 1 order by 1;
-- @name merged
-- @expect [[1, 2, 150], [3, 1, 30], [4, 1, 20]]
create table same_person(customer_key int primary key, person_key int, decided_on date, reason text);
insert into same_person values (2, 1, '2026-03-20', 'same e-mail and phone');
create view person as select customer_key, coalesce(person_key, customer_key) as person_key from (select distinct customer_key from customer_key) left join same_person using (customer_key);
select person_key, count(*) as sales_rows, cast(sum(amount) as int) as sales from sale join customer_key using (source, source_customer_id) join person using (customer_key) group by 1 order by 1;
-- @name wrong_rewrite
-- @expect [[1, 2, 150], [3, 1, 30], [4, 1, 20]]
create table rewritten as select sale_id, case when customer_key = 2 then 1 else customer_key end as customer_key, amount from sale join customer_key using (source, source_customer_id);
select customer_key, count(*) as sales_rows, cast(sum(amount) as int) as sales from rewritten group by 1 order by 1;
-- @name undone
-- @expect [[1, 1, 100], [2, 1, 50], [3, 1, 30], [4, 1, 20]]
delete from same_person where customer_key = 2;
select person_key, count(*) as sales_rows, cast(sum(amount) as int) as sales from sale join customer_key using (source, source_customer_id) join person using (customer_key) group by 1 order by 1;
-- @name chain
-- @expect [["one step", 3], ["to the end of the chain", 2]]
insert into same_person values (2, 1, '2026-03-20', 'e-mail'), (3, 2, '2026-03-25', 'phone');
select 'one step' as lookup, count(distinct person_key) as people from person
union all
select 'to the end of the chain', count(distinct root) from (
  with recursive walk as (select customer_key, customer_key as root from (select distinct customer_key from customer_key) union all select w.customer_key, s.person_key from walk w join same_person s on s.customer_key = w.root)
  select customer_key, min(root) as root from walk group by 1);
