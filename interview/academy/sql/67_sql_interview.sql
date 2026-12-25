-- @name schema
create table rider(id int, joined date); create table ride(id int, rider_id int, requested timestamp, status text, fare decimal(8,2)); create table payment(id int, ride_id int, kind text, amount decimal(8,2));
insert into rider values (1,date '2026-01-05'),(2,date '2026-01-20'),(3,date '2026-02-02'),(4,date '2026-01-11');
insert into ride values (10,1,timestamp '2026-01-06 08:00','done',12),(11,1,timestamp '2026-01-09 08:00','done',9),(12,1,timestamp '2026-02-03 09:00','done',20),(13,2,timestamp '2026-01-21 10:00','cancelled',15),
 (14,2,timestamp '2026-02-10 10:00','done',30),(15,3,timestamp '2026-02-02 07:00','done',8),(16,3,timestamp '2026-02-02 19:00','done',8),(17,1,timestamp '2026-02-28 23:50','done',10);
insert into payment values (1,10,'charge',12),(2,11,'charge',9),(3,12,'charge',20),(4,12,'refund',5),(5,14,'charge',18),(6,14,'charge',12),(7,15,'charge',8),(8,16,'charge',8),(9,17,'charge',10),(10,13,'charge',3);
-- @name wrong_q1
-- @expect [["2026-01", 2, 21.0, 21.0], ["2026-02", 7, 126.0, 81.0]]
select strftime(requested, '%Y-%m') as month, count(*) as rides, sum(fare) as fares, sum(amount) as paid from ride r join payment p on p.ride_id = r.id where status = 'done' group by 1 order by 1;
-- @name q1_month
-- @expect [["2026-01", 2, 21.0, 24.0], ["2026-02", 5, 76.0, 71.0]]
with net as (select ride_id, sum(case kind when 'refund' then -amount else amount end) as net from payment group by ride_id)
select strftime(requested, '%Y-%m') as month, count(*) filter (where status = 'done') as rides, sum(fare) filter (where status = 'done') as fares, sum(coalesce(net, 0)) as net_paid
from ride r left join net on net.ride_id = r.id group by 1 order by 1;
-- @name q2_second_ride
-- @expect [[1, "2026-01-06 08:00:00", 3], [2, "2026-02-10 10:00:00", null], [3, "2026-02-02 07:00:00", 0], [4, null, null]]
with n as (select rider_id, requested, row_number() over (partition by rider_id order by requested, id) as nr from ride where status = 'done')
select r.id as rider, max(requested) filter (where nr = 1) as first_ride, date_diff('day', max(requested) filter (where nr = 1), max(requested) filter (where nr = 2)) as days_to_second
from rider r left join n on n.rider_id = r.id group by r.id order by r.id;
-- @name q3_active
-- @expect [["2026-01", 3, 1, 33.3], ["2026-02", 4, 3, 75.0]]
with month as (select m::date as m from range(date '2026-01-01', date '2026-03-01', interval 1 month) t(m)), active as (select distinct rider_id, date_trunc('month', requested)::date as m from ride where status = 'done')
select strftime(month.m, '%Y-%m') as month, count(*) as riders, count(a.rider_id) as active, round(100.0 * count(a.rider_id) / count(*), 1) as percent
from month join rider r on r.joined < month.m + interval 1 month left join active a on a.rider_id = r.id and a.m = month.m group by month.m order by month.m;
-- @name q4_mismatch
-- @expect [[12, "done", 20.0, 15.0, "refund"], [13, "cancelled", 15.0, 3.0, "charged but not done"]]
select r.id as ride, status, fare, coalesce(sum(case kind when 'refund' then -amount else amount end), 0) as net, case when status <> 'done' then 'charged but not done' when count(*) filter (where kind = 'refund') > 0 then 'refund' else 'check' end as reason
from ride r left join payment p on p.ride_id = r.id group by r.id, status, fare
having coalesce(sum(case kind when 'refund' then -amount else amount end), 0) <> case status when 'done' then fare else 0 end order by r.id;
