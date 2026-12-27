-- @name schema
create table reading(sensor text, ts timestamp, received timestamp, temp decimal(5,1));
insert into reading values ('T1','2026-03-01 00:00','2026-03-01 00:01',4),('T1','2026-03-01 00:10','2026-03-01 00:11',4),('T1','2026-03-01 00:20','2026-03-01 00:21',9),('T1','2026-03-01 00:21','2026-03-01 00:22',10),('T1','2026-03-01 00:22','2026-03-01 00:23',10),
 ('T1','2026-03-01 00:22','2026-03-01 00:40',10),('T1','2026-03-01 00:23','2026-03-01 00:24',9),('T1','2026-03-01 00:24','2026-03-01 00:25',4),('T1','2026-03-01 00:34','2026-03-01 00:35',4),
 ('T2','2026-03-01 00:00','2026-03-01 00:01',5),('T2','2026-03-01 00:10','2026-03-01 00:11',5),('T2','2026-03-01 00:50','2026-03-01 02:10',5);
-- @name wrong_average
-- @expect [["T1", 9, 7.1], ["T2", 3, 5.0]]
select sensor, count(*) as readings, round(avg(temp), 1) as average from reading group by 1 order by 1;
-- @name intervals
-- @expect [["00:00", "00:10", 4.0, 10], ["00:10", "00:20", 4.0, 10], ["00:20", "00:21", 9.0, 1], ["00:21", "00:22", 10.0, 1], ["00:22", "00:23", 10.0, 1], ["00:23", "00:24", 9.0, 1], ["00:24", "00:34", 4.0, 10], ["00:34", "00:44", 4.0, 10]]
create table span as
select sensor, ts, temp, least(coalesce(lead(ts) over w, timestamp '2026-03-01 01:00'), ts + interval 10 minute) as until_ts
from (select distinct sensor, ts, temp from reading) window w as (partition by sensor order by ts);
select strftime(ts, '%H:%M') as "from", strftime(until_ts, '%H:%M') as until, temp, date_diff('minute', ts, until_ts) as minutes from span where sensor = 'T1' order by 1;
-- @name weighted
-- @expect [["T1", 4.5, 44, 73.3, 4], ["T2", 5.0, 30, 50.0, 0]]
select sensor, round(sum(temp * date_diff('minute', ts, until_ts)) / sum(date_diff('minute', ts, until_ts)), 1) as "average over time", sum(date_diff('minute', ts, until_ts)) as "minutes known",
       round(100.0 * sum(date_diff('minute', ts, until_ts)) / 60, 1) as "known %", coalesce(sum(date_diff('minute', ts, until_ts)) filter (where temp > 8), 0) as "minutes above 8" from span group by 1 order by 1;
-- @name known_when
-- @expect [["T1", 8, 8], ["T2", 3, 2]]
select sensor, count(*) as readings, count(*) filter (where received <= timestamp '2026-03-01 01:15') as "arrived by 01:15" from (select sensor, ts, min(received) as received from reading group by 1, 2) group by 1 order by 1;
