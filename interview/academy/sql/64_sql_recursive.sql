-- @name schema
create table part(parent text, child text, qty int);
insert into part values ('bike','wheel',2),('bike','frame',1),('wheel','spoke',30),('wheel','screw',4),('frame','screw',6),('frame','tube',3);
-- @name wrong_no_multiply
-- @expect [["frame", 1], ["screw", 10], ["spoke", 30], ["tube", 3], ["wheel", 2]]
with recursive t as (select child, qty from part where parent = 'bike' union all select p.child, p.qty from t join part p on p.parent = t.child)
select child as part, sum(qty) as needed from t group by child order by child;
-- @name explode
-- @expect [["frame", 1, 1, 1], ["screw", 14, 2, 2], ["spoke", 60, 1, 2], ["tube", 3, 1, 2], ["wheel", 2, 1, 1]]
with recursive t as (
  select child, qty, 1 as level, ['bike', child] as path from part where parent = 'bike'
  union all
  select p.child, t.qty * p.qty, level + 1, list_append(path, p.child) from t join part p on p.parent = t.child where not list_contains(path, p.child)
)
select child as part, sum(qty) as needed, count(*) as places, max(level) as deepest from t group by child order by child;
-- @name steps
-- @expect [[1, "bike > frame", 1], [1, "bike > wheel", 2], [2, "bike > frame > screw", 6], [2, "bike > frame > tube", 3], [2, "bike > wheel > screw", 8], [2, "bike > wheel > spoke", 60]]
with recursive t as (select child, qty, 1 as level, 'bike > ' || child as path from part where parent = 'bike'
  union all select p.child, t.qty * p.qty, level + 1, path || ' > ' || p.child from t join part p on p.parent = t.child)
select level, path, qty from t order by level, path;
-- @name union_loses_equal_rows
-- @expect [["union all", 22], ["union", 14]]
insert into part values ('bike','bell',1),('bell','screw',8);
with recursive a as (select child, qty from part where parent = 'bike' union all select p.child, a.qty * p.qty from a join part p on p.parent = a.child),
u as (select child, qty from part where parent = 'bike' union select p.child, u.qty * p.qty from u join part p on p.parent = u.child)
select 'union all' as written_with, (select sum(qty) from a where child = 'screw') as screws union all select 'union', (select sum(qty) from u where child = 'screw') order by screws desc;
-- @name cycle
-- @expect [["bike > frame > tube > frame"]]
insert into part values ('tube','frame',1);
with recursive t as (select child, ['bike', child] as path, false as cycle from part where parent = 'bike'
  union all select p.child, list_append(path, p.child), list_contains(path, p.child) from t join part p on p.parent = t.child where not cycle)
select array_to_string(path, ' > ') as cycle_found from t where cycle order by 1;
