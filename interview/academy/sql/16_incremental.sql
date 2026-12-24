-- @name schema
create table sale(sale_id int, sold_on date, amount int, loaded_at timestamp, version int);
insert into sale values (1,'2026-03-01',100,'2026-03-01 20:00',1),(2,'2026-03-02',50,'2026-03-02 20:00',1);
create table run1 as select sold_on, sum(amount) as revenue from sale group by 1;
insert into sale values (3,'2026-03-03',70,'2026-03-03 20:00',1),(4,'2026-03-01',30,'2026-03-03 20:00',1),(2,'2026-03-02',40,'2026-03-03 20:00',2),(5,'2026-03-02',25,'2026-03-02 20:00',1);
-- @name truth
-- @expect [["2026-03-01", 130], ["2026-03-02", 65], ["2026-03-03", 70]]
create view sale_now as select * from sale qualify row_number() over (partition by sale_id order by version desc) = 1;
select cast(sold_on as text) as sold_on, sum(amount)::int as revenue from sale_now group by 1 order by 1;
-- @name wrong_event_time
-- @expect [["2026-03-01", 100], ["2026-03-02", 50], ["2026-03-03", 70]]
select cast(sold_on as text) as sold_on, sum(revenue)::int as revenue from (
  select * from run1 union all
  select sold_on, sum(amount) from sale where sold_on > (select max(sold_on) from run1) group by 1
) group by 1 order by 1;
-- @name wrong_add_new_rows
-- @expect [["2026-03-01", 130], ["2026-03-02", 90], ["2026-03-03", 70]]
select cast(sold_on as text) as sold_on, sum(revenue)::int as revenue from (
  select * from run1 union all
  select sold_on, sum(amount) from sale where loaded_at > timestamp '2026-03-02 20:00' group by 1
) group by 1 order by 1;
-- @name affected_days
-- @expect [["2026-03-01"], ["2026-03-02"], ["2026-03-03"]]
create table affected as select distinct sold_on from sale where loaded_at >= timestamp '2026-03-02 20:00' - interval 1 hour;
select cast(sold_on as text) as sold_on from affected order by 1;
-- @name rebuild_affected
-- @expect [["2026-03-01", 130], ["2026-03-02", 65], ["2026-03-03", 70]]
create table run2 as select * from run1 where sold_on not in (select sold_on from affected)
  union all select sold_on, sum(amount) from sale_now where sold_on in (select sold_on from affected) group by 1;
select cast(sold_on as text) as sold_on, revenue::int as revenue from run2 order by 1;
-- @name equals_full_refresh
-- @expect [[0]]
select count(*) as differences from (
  (select sold_on, revenue from run2 except select sold_on, sum(amount) from sale_now group by 1) union all
  (select sold_on, sum(amount) from sale_now group by 1 except select sold_on, revenue from run2));
-- @name moved_day
-- @expect [["2026-03-03"], ["2026-03-04"]]
insert into sale values (3,'2026-03-04',70,'2026-03-04 20:00',2);
with old_days as (select sold_on from sale where sale_id in (select sale_id from sale where loaded_at > timestamp '2026-03-03 20:00'))
select cast(sold_on as text) as must_rebuild from old_days group by 1 order by 1;
