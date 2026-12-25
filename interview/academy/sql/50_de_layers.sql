-- @name schema
create table raw_event(load_id int, line text);
insert into raw_event values (1,'{"id":1,"type":"sale","amount":"100.00","country":"AT"}'),(1,'{"id":2,"type":"sale","amount":"50.00","country":"at "}'),(1,'{"id":3,"type":"refund","amount":"30.00","country":"AT"}'),(2,'{"id":3,"type":"refund","amount":"30.00","country":"AT"}'),(2,'{"id":4,"type":"sale","amount":"n/a","country":"BR"}'),(2,'{"id":5,"type":"sale","amount":"20.00","country":"BR"}');
-- @name wrong_two_marts_from_raw
-- @expect [["finance", 140.0], ["marketing", 230.0]]
select 'finance' as team, sum(try_cast(line->>'amount' as decimal(10,2)) * case when line->>'type' = 'refund' then -1 else 1 end) as revenue from (select distinct line from raw_event)
union all select 'marketing', sum(try_cast(line->>'amount' as decimal(10,2))) from raw_event order by 1;
-- @name clean_v1
-- @expect [["AT", 180.0], ["BR", 20.0]]
create table clean_v1 as select distinct cast(line->>'id' as int) as id, upper(trim(line->>'country')) as country, try_cast(line->>'amount' as decimal(10,2)) as amount from raw_event;
select country, sum(amount) as revenue from clean_v1 group by 1 order by 1;
-- @name lost_without_raw
-- @expect [["id, country, amount"]]
select string_agg(column_name, ', ' order by ordinal_position) as columns_in_the_cleaned_table from information_schema.columns where table_name = 'clean_v1';
-- @name clean_v2
-- @expect [["AT", 120.0], ["BR", 20.0]]
create view clean as
select cast(line->>'id' as int) as id, upper(trim(line->>'country')) as country, line->>'type' as type,
       try_cast(line->>'amount' as decimal(10,2)) as amount, min(load_id) as first_load
from raw_event group by all;
create view fact_sale as select id, country, case type when 'refund' then -amount else amount end as amount from clean where amount is not null;
select country, sum(amount) as revenue from fact_sale group by 1 order by 1;
-- @name rejected
-- @expect [[4, "BR", "sale", null]]
select id, country, type, amount from clean where amount is null;
-- @name accounted
-- @expect [[6, 5, 4, 1]]
select (select count(*) from raw_event) as raw_rows, (select count(*) from clean) as distinct_events, (select count(*) from fact_sale) as in_the_star, (select count(*) from clean where amount is null) as rejected;
