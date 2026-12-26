-- @name schema
create table job(employee text, dept text, fte decimal(3,2), valid_from date, valid_to date);  -- valid_to is the first day after
insert into job values ('E1','Sales',1,'2024-01-01','9999-12-31'),('E2','Sales',1,'2024-01-01','2025-04-01'),('E2','Ops',1,'2025-04-01','9999-12-31'),('E3','Sales',0.5,'2024-06-01','2025-07-01'),('E4','Ops',1,'2025-02-01','2025-10-01'),
 ('E5','Ops',1,'2025-09-01','9999-12-31'),('E6','Ops',1,'2024-01-01','2025-03-01'),('E6','Ops',0.8,'2025-06-01','9999-12-31'),('E7','Ops',1,'2025-10-01','9999-12-31');
create table month_end as select cast(range as date) - 1 as day from range(timestamp '2025-01-01', timestamp '2026-02-01', interval 1 month);
-- @name wrong_leavers
-- @expect [["Ops", 2, 4], ["Sales", 2, 1]]
select dept, count(*) filter (where valid_to between date '2025-01-01' and date '2025-12-31') as leavers, count(distinct employee) filter (where valid_to = date '9999-12-31') as "people today" from job group by 1 order by 1;
-- @name headcount
-- @expect [["2024-12-31", 4, 3.5, 3, 1], ["2025-03-31", 4, 3.5, 3, 1], ["2025-06-30", 5, 4.3, 2, 3], ["2025-09-30", 5, 4.8, 1, 4], ["2025-12-31", 5, 4.8, 1, 4]]
create table headcount as select day, dept, count(*) as people, sum(fte) as fte from month_end join job on valid_from <= day and valid_to > day group by 1, 2;
select strftime(day, '%Y-%m-%d') as "month end", sum(people) as people, sum(fte) as fte, sum(people) filter (where dept = 'Sales') as sales, sum(people) filter (where dept = 'Ops') as ops from headcount where month(day) in (3, 6, 9, 12) group by day order by day;
-- @name exits
-- @expect [["E2", "Sales", "2025-04-01", "moved"], ["E3", "Sales", "2025-07-01", "left"], ["E4", "Ops", "2025-10-01", "left"], ["E6", "Ops", "2025-03-01", "came back"]]
create table exits as
select employee, dept, valid_to as left_on, case when next_from = valid_to then 'moved' when next_from is not null then 'came back' else 'left' end as kind
from (select *, lead(valid_from) over (partition by employee order by valid_from) as next_from from job) where valid_to between date '2025-01-01' and date '2025-12-31';
select employee, dept, strftime(left_on, '%Y-%m-%d') as "job ended", kind from exits order by 1;
-- @name attrition
-- @expect [["Ops", 1, 2.62, 38.2], ["Sales", 1, 1.85, 54.2], ["company", 2, 4.46, 44.8]]
select dept, leavers, round(average, 2) as "average headcount", round(100 * leavers / average, 1) as "attrition %"
from (select dept, avg(people) as average from headcount group by 1) join (select dept, count(*) filter (where kind = 'left') as leavers from exits group by 1) using (dept)
union all select 'company', (select count(*) from exits where kind = 'left'), round(avg(n), 2), round(100 * (select count(*) from exits where kind = 'left') / avg(n), 1) from (select day, sum(people) as n from headcount group by 1) order by 1;
