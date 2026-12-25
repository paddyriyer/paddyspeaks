-- @name schema
create table org(unit text, parent text, valid_from date, valid_to date);
insert into org values ('Company',null,'2025-01-01','9999-12-31'),('Sales','Company','2025-01-01','9999-12-31'),('Legal','Company','2025-01-01','9999-12-31'),('West','Sales','2025-01-01','9999-12-31'),('East','Sales','2025-01-01','9999-12-31'),
 ('Team 1','West','2025-01-01','2026-03-01'),('Team 1','East','2026-03-01','9999-12-31'),('Team 2','East','2025-01-01','9999-12-31');
create table cost(month date, unit text, amount int);
insert into cost values ('2026-02-01','Team 1',100),('2026-02-01','Team 2',50),('2026-02-01','Legal',30),('2026-02-01','West',10),('2026-03-01','Team 1',100),('2026-03-01','Team 2',50),('2026-03-01','Legal',30),('2026-03-01','West',10);
-- @name wrong_fixed_levels
-- @expect [["Sales", "East", 50, 190], ["Sales", "West", 100, 190]]
create view levels as select t.unit as team, r.unit as region, d.unit as division from org t join org r on t.parent = r.unit join org d on r.parent = d.unit join org c on d.parent = c.unit where t.valid_from <= date '2026-02-01' and t.valid_to > date '2026-02-01';
select division, region, cast(sum(amount) as int) as cost, (select cast(sum(amount) as int) from cost where month = '2026-02-01') as all_cost from cost join levels on team = unit where month = '2026-02-01' group by 1, 2 order by 1, 2;
-- @name closure
-- @expect [["Sales", "Sales", 0], ["Sales", "East", 1], ["Sales", "West", 1], ["Sales", "Team 1", 2], ["Sales", "Team 2", 2], ["West", "West", 0], ["West", "Team 1", 1]]
create table org_tree as
with recursive months as (select distinct month from cost),
walk as (select month, unit as ancestor, unit, 0 as depth from org, months where valid_from <= month and valid_to > month
         union all select w.month, w.ancestor, o.unit, depth + 1 from walk w join org o on o.parent = w.unit and o.valid_from <= w.month and o.valid_to > w.month)
select * from walk;
select ancestor, unit, depth from org_tree where month = '2026-02-01' and ancestor in ('Sales', 'West') order by 1, 3, 2;
-- @name rollup
-- @expect [["Company", 190, 190], ["Sales", 160, 160], ["West", 110, 10], ["Team 1", 100, 100], ["East", 50, 150], ["Team 2", 50, 50], ["Legal", 30, 30]]
select ancestor as unit, cast(sum(amount) filter (month = '2026-02-01') as int) as february, cast(sum(amount) filter (month = '2026-03-01') as int) as march from org_tree join cost using (month, unit) group by 1 order by 2 desc, 1;
-- @name wrong_total
-- @expect [[690, 190]]
select cast(sum(amount) as int) as summed_over_all_units, (select cast(sum(amount) as int) from cost where month = '2026-02-01') as company from org_tree join cost using (month, unit) where month = '2026-02-01';
-- @name restated
-- @expect [["East", 150], ["West", 10]]
select ancestor as unit, cast(sum(amount) as int) as february_in_the_new_organisation from cost c join org_tree t on t.unit = c.unit and t.month = date '2026-03-01' where c.month = '2026-02-01' and ancestor in ('West', 'East') group by 1 order by 1;
-- @name cycle
-- @expect [["X", "X > Z > Y > X"], ["Y", "Y > X > Z > Y"], ["Z", "Z > Y > X > Z"]]
create table bad(unit text, parent text);
insert into bad values ('X','Z'),('Y','X'),('Z','Y'),('Top',null),('Fine','Top');
with recursive walk as (select unit, parent, [unit] as path, false as cycle from bad union all select w.unit, b.parent, list_append(path, b.unit), list_contains(path, b.unit) from walk w join bad b on b.unit = w.parent where not cycle)
select unit, array_to_string(path, ' > ') as path from walk where cycle order by 1;
