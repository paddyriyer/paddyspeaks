-- @name schema
create table dim(customer_id text, region text, valid_from date, valid_to date, deleted boolean);
insert into dim values ('C1','West','2026-01-01','9999-12-31',false),('C2','North','2026-01-01','9999-12-31',false),('C3','South','2026-01-01','9999-12-31',false);
create table change(customer_id text, region text, changed_on date, seq int, op text);
insert into change values ('C1','East','2026-03-10',10,'U'),('C2','North','2026-03-10',11,'U'),('C3',null,'2026-03-10',12,'D'),
 ('C4','West','2026-03-10',13,'I'),('C4','East','2026-03-10',14,'U');
-- @name wrong_single_merge
-- @expect [["C1", "West", "2026-01-01", "2026-03-10"], ["C2", "North", "2026-01-01", "2026-03-10"], ["C3", "South", "2026-01-01", "2026-03-10"], ["C4", "East", "2026-03-10", "9999-12-31"]]
create table d1 as select * from dim;
merge into d1 t using (select * from change qualify row_number() over (partition by customer_id order by seq desc) = 1) s
on t.customer_id = s.customer_id and t.valid_to = date '9999-12-31'
when matched then update set valid_to = s.changed_on
when not matched then insert values (s.customer_id, s.region, s.changed_on, date '9999-12-31', s.op = 'D');
select customer_id, region, cast(valid_from as text) as valid_from, cast(valid_to as text) as valid_to from d1 order by 1, 3;
-- @name staged
-- @expect [["C1", "C1", "East", "U"], [null, "C1", "East", "U"], ["C2", "C2", "North", "U"], ["C3", "C3", null, "D"], [null, "C3", null, "D"], ["C4", "C4", "East", "U"]]
create table latest as select * from change qualify row_number() over (partition by customer_id, changed_on order by seq desc) = 1;
create table staged as
  select l.customer_id as match_id, l.* from latest l
  union all
  select null, l.* from latest l join dim t on t.customer_id = l.customer_id and t.valid_to = date '9999-12-31'
  where l.op = 'D' or t.region is distinct from l.region;
select match_id, customer_id, region, op from staged order by customer_id, match_id nulls last;
-- @name type2
-- @expect [["C1", "West", "2026-01-01", "2026-03-10", false], ["C1", "East", "2026-03-10", "9999-12-31", false], ["C2", "North", "2026-01-01", "9999-12-31", false], ["C3", "South", "2026-01-01", "2026-03-10", false], ["C3", null, "2026-03-10", "9999-12-31", true], ["C4", "East", "2026-03-10", "9999-12-31", false]]
create table d2 as select * from dim;
merge into d2 t using staged s on t.customer_id = s.match_id and t.valid_to = date '9999-12-31'
when matched and (s.op = 'D' or t.region is distinct from s.region) then update set valid_to = s.changed_on
when not matched then insert values (s.customer_id, s.region, s.changed_on, date '9999-12-31', s.op = 'D');
select customer_id, region, cast(valid_from as text) as valid_from, cast(valid_to as text) as valid_to, deleted from d2 order by 1, 3;
-- @name rerun_staged
-- @expect [[6, 0]]
create table staged_again as
  select l.customer_id as match_id, l.* from latest l
  union all
  select null, l.* from latest l join d2 t on t.customer_id = l.customer_id and t.valid_to = date '9999-12-31'
  where not (t.deleted and l.op = 'D') and (l.op = 'D' or t.region is distinct from l.region);
merge into d2 t using staged_again s on t.customer_id = s.match_id and t.valid_to = date '9999-12-31'
when matched and not (t.deleted and s.op = 'D') and (s.op = 'D' or t.region is distinct from s.region) then update set valid_to = s.changed_on
when not matched then insert values (s.customer_id, s.region, s.changed_on, date '9999-12-31', s.op = 'D');
select count(*) as rows_after_rerun, count(*) filter (valid_from = valid_to) as empty_rows from d2;
-- @name late_change
-- @expect [["C1", "West", "2026-01-01", "2026-02-15", false], ["C1", "North", "2026-02-15", "2026-03-10", false], ["C1", "East", "2026-03-10", "9999-12-31", false], ["C2", "North", "2026-01-01", "9999-12-31", false], ["C3", "South", "2026-01-01", "2026-03-10", false], ["C3", null, "2026-03-10", "9999-12-31", true], ["C4", "East", "2026-03-10", "9999-12-31", false]]
create table event_log as
  select customer_id, region, valid_from as changed_on, 0 as seq, 'I' as op from dim
  union all select * from change
  union all select 'C1', 'North', date '2026-02-15', 20, 'U';
create view d3 as
with one as (select * from event_log qualify row_number() over (partition by customer_id, changed_on order by seq desc) = 1),
diff as (select *, lag(region) over w as before, lag(op) over w as before_op from one window w as (partition by customer_id order by changed_on)),
kept as (select * from diff where before_op is null or region is distinct from before or (op = 'D') <> (before_op = 'D'))
select customer_id, region, changed_on as valid_from, coalesce(lead(changed_on) over (partition by customer_id order by changed_on), date '9999-12-31') as valid_to, op = 'D' as deleted from kept;
select customer_id, region, cast(valid_from as text) as valid_from, cast(valid_to as text) as valid_to, deleted from d3 order by 1, 3;
-- @name assertions
-- @expect [["empty interval", 0], ["gap", 0], ["more than one current", 0], ["overlap", 0]]
select 'overlap' as test, count(*) as bad from d3 a join d3 b on a.customer_id = b.customer_id and a.valid_from < b.valid_from and a.valid_to > b.valid_from
union all select 'gap', count(*) from (select valid_to, lead(valid_from) over (partition by customer_id order by valid_from) as n from d3) where n <> valid_to
union all select 'more than one current', count(*) from (select 1 from d3 where valid_to = date '9999-12-31' group by customer_id having count(*) > 1)
union all select 'empty interval', count(*) from d3 where valid_from >= valid_to order by 1;
