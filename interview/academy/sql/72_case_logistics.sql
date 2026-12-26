-- @name schema
create table parcel(parcel_id text, service_days int);
insert into parcel values ('P1',2),('P2',2),('P3',2),('P4',2),('P5',2),('P6',2);
create table scan(parcel_id text, kind text, ts timestamp);
insert into scan values ('P1','pickup','2026-03-02 10:00'),('P1','delivered','2026-03-03 15:00'),
 ('P2','pickup','2026-03-02 11:00'),('P2','attempt','2026-03-04 12:00'),('P2','delivered','2026-03-05 12:00'),
 ('P3','pickup','2026-03-02 12:00'),('P3','hub','2026-03-03 02:00'),
 ('P4','pickup','2026-03-06 16:00'),('P4','delivered','2026-03-10 09:00'),('P4','delivered','2026-03-10 09:00'),
 ('P5','pickup','2026-03-10 09:00'),('P6','hub','2026-03-03 03:00'),('P6','delivered','2026-03-04 10:00');
create table workday(day date, n int);  -- n counts the working days
insert into workday select d, row_number() over (order by d) from (select cast(range as date) d from range(timestamp '2026-02-23', timestamp '2026-04-01', interval 1 day)) where isodow(d) < 6;
-- @name wrong_calendar_days
-- @expect [[3, 1, 33.3]]
select count(*) as delivered, count(*) filter (where cast(d as date) <= cast(p as date) + 2) as "on time",
       round(100.0 * count(*) filter (where cast(d as date) <= cast(p as date) + 2) / count(*), 1) as "on time %"
from (select max(ts) filter (where kind = 'pickup') p, max(ts) filter (where kind = 'delivered') d from scan group by parcel_id) where p is not null and d is not null;
-- @name milestones
-- @expect [["P1", "Mon 02 Mar", "Wed 04 Mar", "Tue 03 Mar", "Tue 03 Mar"], ["P2", "Mon 02 Mar", "Wed 04 Mar", "Wed 04 Mar", "Thu 05 Mar"], ["P3", "Mon 02 Mar", "Wed 04 Mar", null, null], ["P4", "Fri 06 Mar", "Tue 10 Mar", "Tue 10 Mar", "Tue 10 Mar"], ["P5", "Tue 10 Mar", "Thu 12 Mar", null, null], ["P6", null, null, "Wed 04 Mar", "Wed 04 Mar"]]
create table trip as
select parcel_id, min(ts) filter (where kind = 'pickup') as picked, min(ts) filter (where kind in ('attempt', 'delivered')) as first_try,
       min(ts) filter (where kind = 'delivered') as delivered, count(*) - count(distinct (kind, ts)) as repeated
from parcel left join scan using (parcel_id) group by 1;
create table promise as
select t.*, w2.day as due from trip t join parcel using (parcel_id) left join workday w1 on w1.day = cast(picked as date) left join workday w2 on w2.n = w1.n + service_days;
select parcel_id as parcel, strftime(picked, '%a %d %b') as picked, strftime(due, '%a %d %b') as due, strftime(first_try, '%a %d %b') as "first try", strftime(delivered, '%a %d %b') as delivered from promise order by 1;
-- @name on_time
-- @expect [["late", 1], ["late, not delivered", 1], ["no pickup scan", 1], ["not due yet", 1], ["on time", 2]]
select status, count(*) as parcels from (
  select case when picked is null then 'no pickup scan' when due >= date '2026-03-11' and delivered is null then 'not due yet'
              when delivered is null then 'late, not delivered' when cast(delivered as date) <= due then 'on time' else 'late' end as status
  from promise) group by 1 order by 1;
-- @name wrong_delivered_only
-- @expect [[3, 2, 66.7]]
select count(*) as delivered, count(*) filter (where cast(delivered as date) <= due) as "on time", round(100.0 * count(*) filter (where cast(delivered as date) <= due) / count(*), 1) as "on time %" from promise where picked is not null and delivered is not null;
-- @name rate
-- @expect [[4, 2, 50.0, 75.0]]
select count(*) as due, count(*) filter (where cast(delivered as date) <= due) as "on time", round(100.0 * count(*) filter (where cast(delivered as date) <= due) / count(*), 1) as "on time %",
       round(100.0 * count(*) filter (where cast(first_try as date) <= due) / count(*), 1) as "first try on time %"
from promise where picked is not null and (due < date '2026-03-11' or delivered is not null);
