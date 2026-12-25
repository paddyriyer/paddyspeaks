-- @name schema
create table claim_event(claim_id text, event_date date, event text, amount int);
insert into claim_event values ('A','2026-01-05','opened',0),('A','2026-01-18','paid',500),('A','2026-01-20','closed',0),('A','2026-03-05','reopened',0),('A','2026-03-20','paid',200),
 ('B','2026-01-10','opened',0),('B','2026-02-10','paid',300),('B','2026-02-15','closed',0),('C','2026-02-01','opened',0);
create table month_end(d date);
insert into month_end values ('2026-01-31'),('2026-02-28'),('2026-03-31');
-- @name accumulating
-- @expect [["A", "2026-01-05", "2026-01-20", null, 1, 700], ["B", "2026-01-10", "2026-02-15", "2026-02-15", 0, 300], ["C", "2026-02-01", null, null, 0, 0]]
create table claim as
select claim_id, min(event_date) filter (event = 'opened') as opened_on, min(event_date) filter (event = 'closed') as first_closed_on,
       case when arg_max(event, event_date) filter (event in ('opened','closed','reopened')) = 'closed' then max(event_date) filter (event = 'closed') end as closed_on,
       count(*) filter (event = 'reopened') as reopened, sum(amount) as paid
from claim_event group by 1;
select claim_id, cast(opened_on as text) as opened_on, cast(first_closed_on as text) as first_closed_on, cast(closed_on as text) as closed_on, reopened, cast(paid as int) as paid from claim order by 1;
-- @name wrong_open_from_accumulating
-- @expect [["2026-01-31", 2], ["2026-02-28", 2], ["2026-03-31", 2]]
select cast(d as text) as month_end, count(*) as open_claims from month_end join claim on opened_on <= d and (closed_on is null or closed_on > d) group by 1 order by 1;
-- @name periodic
-- @expect [["2026-01-31", 1, 500], ["2026-02-28", 1, 800], ["2026-03-31", 2, 1000]]
create table claim_month as
select d as month_end, claim_id, sum(amount) as paid_to_date,
       arg_max(event, event_date) filter (event in ('opened','closed','reopened')) <> 'closed' as is_open
from month_end join claim_event on event_date <= d group by all;
select cast(month_end as text) as month_end, count(*) filter (is_open) as open_claims, cast(sum(paid_to_date) as int) as paid_to_date
from claim_month group by 1 order by 1;
-- @name transactions
-- @expect [["2026-01", 500], ["2026-02", 300], ["2026-03", 200]]
select strftime(event_date, '%Y-%m') as month, cast(sum(amount) as int) as paid from claim_event where event = 'paid' group by 1 order by 1;
-- @name wrong_sum_of_snapshots
-- @expect [[2300, 1000]]
select cast(sum(paid_to_date) as int) as summed_snapshots, (select cast(sum(amount) as int) from claim_event) as really_paid from claim_month;
