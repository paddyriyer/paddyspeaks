-- @name schema
create table click(user_id text, click_id int, ts timestamp);
insert into click values
 ('U1',1,'2026-03-01 09:00'),('U1',2,'2026-03-01 09:20'),('U1',3,'2026-03-01 09:50'),('U1',4,'2026-03-01 10:21'),
 ('U2',5,'2026-03-01 23:50'),('U2',6,'2026-03-02 00:10'),('U2',7,'2026-03-02 00:10'),
 ('U3',8,'2026-03-01 12:00');
create table outage(service text, started timestamp, ended timestamp);
insert into outage values
 ('api','2026-03-01 10:00','2026-03-01 12:00'),('api','2026-03-01 10:30','2026-03-01 10:45'),('api','2026-03-01 11:30','2026-03-01 11:50'),
 ('api','2026-03-01 14:00','2026-03-01 14:10'),('api','2026-03-01 14:10','2026-03-01 14:30');
-- @name gaps
-- @expect [["U1", 1, "01 09:00", null, 1], ["U1", 2, "01 09:20", 20, 0], ["U1", 3, "01 09:50", 30, 0], ["U1", 4, "01 10:21", 31, 1], ["U2", 5, "01 23:50", null, 1], ["U2", 6, "02 00:10", 20, 0], ["U2", 7, "02 00:10", 0, 0], ["U3", 8, "01 12:00", null, 1]]
select user_id, click_id, strftime(ts, '%d %H:%M') as clicked, date_diff('minute', lag(ts) over w, ts) as gap,
       case when lag(ts) over w is null or ts - lag(ts) over w > interval 30 minute then 1 else 0 end as starts
from click window w as (partition by user_id order by ts, click_id) order by user_id, ts, click_id;
-- @name sessions
-- @expect [["U1", 1, "01 09:00", 3, 50], ["U1", 2, "01 10:21", 1, 0], ["U2", 1, "01 23:50", 3, 20], ["U3", 1, "01 12:00", 1, 0]]
with marked as (
  select *, case when lag(ts) over w is null or ts - lag(ts) over w > interval 30 minute then 1 else 0 end as starts
  from click window w as (partition by user_id order by ts, click_id)
), numbered as (
  select *, sum(starts) over (partition by user_id order by ts, click_id rows unbounded preceding) as session_no from marked
)
select user_id, session_no, strftime(min(ts), '%d %H:%M') as started, count(*) as clicks, date_diff('minute', min(ts), max(ts)) as minutes
from numbered group by user_id, session_no order by user_id, session_no;
-- @name wrong_split_by_day
-- @expect [["U1", 2], ["U2", 2], ["U3", 1]]
with marked as (
  select *, case when lag(ts) over w is null or ts - lag(ts) over w > interval 30 minute then 1 else 0 end as starts
  from click window w as (partition by user_id, cast(ts as date) order by ts, click_id)
)
select user_id, sum(starts) as sessions from marked group by user_id order by user_id;
-- @name wrong_previous_end
-- @expect [["10:00", "12:00", 120], ["11:30", "11:50", 20], ["14:00", "14:30", 30]]
with marked as (
  select *, case when started <= lag(ended) over (partition by service order by started, ended) then 0 else 1 end as starts from outage
), numbered as (select *, sum(starts) over (partition by service order by started, ended rows unbounded preceding) as island from marked)
select strftime(min(started), '%H:%M') as started, strftime(max(ended), '%H:%M') as ended, date_diff('minute', min(started), max(ended)) as minutes
from numbered group by service, island order by min(started);
-- @name islands
-- @expect [["10:00", "12:00", 120], ["14:00", "14:30", 30]]
with marked as (
  select *, case when started <= max(ended) over (partition by service order by started, ended rows between unbounded preceding and 1 preceding)
                 then 0 else 1 end as starts from outage
), numbered as (select *, sum(starts) over (partition by service order by started, ended rows unbounded preceding) as island from marked)
select strftime(min(started), '%H:%M') as started, strftime(max(ended), '%H:%M') as ended, date_diff('minute', min(started), max(ended)) as minutes
from numbered group by service, island order by min(started);
-- @name check_every_minute
-- @expect [[150]]
with m as (select unnest(generate_series(timestamp '2026-03-01 09:00', timestamp '2026-03-01 16:00', interval 1 minute)) as t)
select count(*) as minutes_down from m where exists (select 1 from outage where t >= started and t < ended);
-- @name dates_with_row_number
-- @expect [["2026-03-01", "2026-03-03", 3], ["2026-03-06", "2026-03-06", 1]]
with d(day) as (values (date '2026-03-01'),(date '2026-03-02'),(date '2026-03-02'),(date '2026-03-03'),(date '2026-03-06')),
g as (select day, day - cast(dense_rank() over (order by day) as int) as grp from d)
select cast(min(day) as text) as first_day, cast(max(day) as text) as last_day, count(distinct day) as days from g group by grp order by 1;
