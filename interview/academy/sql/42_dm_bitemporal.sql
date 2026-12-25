-- @name schema
create table salary(employee text, salary int, valid_from date, valid_to date, known_from date, known_to date);
insert into salary values
 ('Eva',5000,'2026-01-01','9999-12-31','2026-01-01','2026-03-20'),
 ('Eva',5000,'2026-01-01','2026-02-01','2026-03-20','9999-12-31'),
 ('Eva',5500,'2026-02-01','9999-12-31','2026-03-20','2026-04-10'),
 ('Eva',5400,'2026-02-01','9999-12-31','2026-04-10','9999-12-31');
create table payday(month date, paid_on date);
insert into payday values ('2026-01-01','2026-01-31'),('2026-02-01','2026-02-28'),('2026-03-01','2026-03-31');
-- @name rows
-- @expect [[5000, "2026-01-01", "9999-12-31", "2026-01-01", "2026-03-20"], [5000, "2026-01-01", "2026-02-01", "2026-03-20", "9999-12-31"], [5500, "2026-02-01", "9999-12-31", "2026-03-20", "2026-04-10"], [5400, "2026-02-01", "9999-12-31", "2026-04-10", "9999-12-31"]]
select salary, cast(valid_from as text) as valid_from, cast(valid_to as text) as valid_to, cast(known_from as text) as known_from, cast(known_to as text) as known_to from salary order by known_from, valid_from;
-- @name wrong_type_2
-- @expect [["2026-01", 5000], ["2026-02", 5400], ["2026-03", 5400]]
create table type2 as select employee, salary, valid_from, valid_to from salary where known_to = '9999-12-31';
select strftime(month, '%Y-%m') as month, salary as type_2_says_we_paid from payday join type2 on month >= valid_from and month < valid_to order by 1;
-- @name both_clocks
-- @expect [["2026-01", 5000, 5000, 5000, 0], ["2026-02", 5000, 5500, 5400, 400], ["2026-03", 5500, 5500, 5400, -100]]
create macro salary_at(v, k) as (
  select salary from salary
  where v >= valid_from and v < valid_to and k >= known_from and k < known_to);
select strftime(month, '%Y-%m') as month, salary_at(month, paid_on) as paid,
       salary_at(month, date '2026-03-25') as known_on_25_march, salary_at(month, date '2026-04-30') as known_today,
       salary_at(month, date '2026-04-30') - salary_at(month, paid_on) as still_owed
from payday order by 1;
-- @name tests
-- @expect [["overlap in both times", 0], ["employee and day without exactly one salary", 0]]
select 'overlap in both times' as test, count(*) as bad from salary a join salary b on a.employee = b.employee and a.rowid < b.rowid and a.valid_from < b.valid_to and b.valid_from < a.valid_to and a.known_from < b.known_to and b.known_from < a.known_to
union all select 'employee and day without exactly one salary', count(*) from (select 1 from payday, (values (date '2026-01-31'), (date '2026-03-25'), (date '2026-04-30')) k(d) left join salary on month >= valid_from and month < valid_to and k.d >= known_from and k.d < known_to group by month, k.d having count(salary) <> 1);
