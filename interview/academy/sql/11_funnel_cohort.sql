-- @name schema
create table event(user_id text, step text, ts timestamp);
insert into event values
 ('U1','view','2026-03-01 10:00'),('U1','cart','2026-03-01 10:05'),('U1','buy','2026-03-01 10:09'),
 ('U2','view','2026-03-01 11:00'),('U2','cart','2026-03-02 09:00'),
 ('U3','cart','2026-03-01 08:00'),('U3','view','2026-03-01 12:00'),('U3','buy','2026-03-01 12:10'),
 ('U4','view','2026-03-01 13:00'),('U4','cart','2026-03-01 13:01'),('U4','buy','2026-03-20 09:00'),
 ('U5','buy','2026-03-01 15:00'),
 ('U6','view','2026-03-01 16:00');
create table signup(user_id text, signed_up date);
insert into signup values ('A1','2026-01-10'),('A2','2026-01-20'),('A3','2026-02-05'),('A4','2026-02-20'),('A5','2026-03-03');
create table activity(user_id text, active_on date);
insert into activity values ('A1','2026-01-10'),('A1','2026-02-11'),('A1','2026-03-12'),('A2','2026-01-20'),('A2','2026-03-25'),('A3','2026-02-05'),('A3','2026-03-08'),('A4','2026-02-20'),('A5','2026-03-03');
-- @name wrong_independent_counts
-- @expect [[5, 4, 4]]
select count(distinct user_id) filter (step = 'view') as viewed, count(distinct user_id) filter (step = 'cart') as added,
       count(distinct user_id) filter (step = 'buy') as bought from event;
-- @name per_user
-- @expect [["U1", "2026-03-01 10:00:00", "2026-03-01 10:05:00", "2026-03-01 10:09:00"], ["U2", "2026-03-01 11:00:00", "2026-03-02 09:00:00", null], ["U3", "2026-03-01 12:00:00", null, null], ["U4", "2026-03-01 13:00:00", "2026-03-01 13:01:00", null], ["U6", "2026-03-01 16:00:00", null, null]]
with v as (select user_id, min(ts) as viewed_at from event where step = 'view' group by 1),
     c as (select v.user_id, min(e.ts) as added_at from v join event e on e.user_id = v.user_id and e.step = 'cart'
             and e.ts >= v.viewed_at and e.ts < v.viewed_at + interval 7 day group by 1),
     b as (select v.user_id, min(e.ts) as bought_at from v join c using (user_id) join event e on e.user_id = v.user_id and e.step = 'buy'
             and e.ts >= c.added_at and e.ts < v.viewed_at + interval 7 day group by 1)
select v.user_id, viewed_at, added_at, bought_at from v left join c using (user_id) left join b using (user_id) order by 1;
-- @name ordered_funnel
-- @expect [[5, 3, 1]]
with v as (select user_id, min(ts) as viewed_at from event where step = 'view' group by 1),
     c as (select v.user_id, min(e.ts) as added_at from v join event e on e.user_id = v.user_id and e.step = 'cart'
             and e.ts >= v.viewed_at and e.ts < v.viewed_at + interval 7 day group by 1),
     b as (select v.user_id, min(e.ts) as bought_at from v join c using (user_id) join event e on e.user_id = v.user_id and e.step = 'buy'
             and e.ts >= c.added_at and e.ts < v.viewed_at + interval 7 day group by 1)
select count(*) as viewed, count(added_at) as added, count(bought_at) as bought
from v left join c using (user_id) left join b using (user_id);
-- @name wrong_retention
-- @expect [[0, 5, 5, 100.0], [1, 2, 5, 40.0], [2, 2, 5, 40.0]]
with a as (select s.user_id, date_trunc('month', signed_up)::date as cohort, datediff('month', signed_up, active_on) as n
           from signup s join activity using (user_id))
select n as month_number, count(distinct user_id) as active, (select count(*) from signup) as signed_up,
       round(100.0 * count(distinct user_id) / (select count(*) from signup), 1) as retained_pct from a group by 1 order by 1;
-- @name retention
-- @expect [["2026-01-01", 0, 2, 2, 100.0], ["2026-01-01", 1, 2, 1, 50.0], ["2026-01-01", 2, 2, 2, 100.0], ["2026-02-01", 0, 2, 2, 100.0], ["2026-02-01", 1, 2, 1, 50.0], ["2026-03-01", 0, 1, 1, 100.0]]
with cohort as (select date_trunc('month', signed_up)::date as cohort, count(*) as users from signup group by 1),
     grid as (select cohort, users, n from cohort, range(0, 3) t(n) where cohort + to_months(n::int) <= date '2026-03-01'),
     act as (select distinct user_id, date_trunc('month', signed_up)::date as cohort, datediff('month', signed_up, active_on) as n from signup join activity using (user_id))
select g.cohort, g.n as month_number, g.users, count(a.user_id) as active, round(100.0 * count(a.user_id) / g.users, 1) as retained_pct
from grid g left join act a using (cohort, n) group by 1, 2, 3 order by 1, 2;
