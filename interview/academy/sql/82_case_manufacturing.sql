-- @name schema
create table test(unit text, station int, attempt int, passed boolean);  -- a failed unit is repaired and tested again, or scrapped
insert into test values ('U1',1,1,true),('U1',2,1,true),('U2',1,1,false),('U2',1,2,true),('U2',2,1,true),('U3',1,1,true),('U3',2,1,false),('U3',2,2,false),('U3',2,3,true),('U4',1,1,false),('U4',1,2,false),('U5',1,1,true),('U5',2,1,true);
create table defect(unit text, station int, attempt int, kind text);
insert into defect values ('U2',1,1,'scratch'),('U3',2,1,'solder'),('U3',2,1,'scratch'),('U3',2,2,'solder'),('U4',1,1,'crack'),('U4',1,2,'crack');
-- @name wrong_tests
-- @expect [[1, 7, 4, 57.1], [2, 6, 4, 66.7]]
select station, count(*) as tests, count(*) filter (where passed) as passed, round(100.0 * count(*) filter (where passed) / count(*), 1) as "yield %" from test group by 1 order by 1;
-- @name station_yield
-- @expect [[1, 5, 3, 60.0, 4, 80.0], [2, 4, 3, 75.0, 4, 100.0]]
create table result as select unit, station, max(attempt) as attempts, min_by(passed, attempt) as first_ok, max_by(passed, attempt) as final_ok from test group by 1, 2;
select station, count(*) as units, count(*) filter (where first_ok) as "good at once", round(100.0 * count(*) filter (where first_ok) / count(*), 1) as "first-pass yield %",
       count(*) filter (where final_ok) as "good in the end", round(100.0 * count(*) filter (where final_ok) / count(*), 1) as "final yield %" from result group by 1 order by 1;
-- @name line_yield
-- @expect [[5, 4, 2, 80.0, 40.0]]
select count(*) as started, count(*) filter (where ok) as finished, count(*) filter (where clean) as "without any repair", round(100.0 * count(*) filter (where ok) / count(*), 1) as "final yield %", round(100.0 * count(*) filter (where clean) / count(*), 1) as "clean yield %"
from (select unit, bool_and(final_ok) and max(station) = 2 as ok, bool_and(first_ok) and max(station) = 2 as clean from result group by 1);
-- @name wrong_defect_join
-- @expect [[14, 6]]
select count(*) as tests, count(d.kind) as defects from test left join defect d using (unit, station, attempt);
-- @name defects
-- @expect [["scratch", 2, 2], ["crack", 2, 1], ["solder", 2, 1]]
select kind, count(*) as found, count(distinct unit) as units from defect group by 1 order by 3 desc, 1;
