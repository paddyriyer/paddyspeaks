-- @name schema
create table action(id int, device text, ts timestamp, member text, kind text);  -- member is empty before sign-in
insert into action values (1,'D1','2026-03-01 08:00',null,'view'),(2,'D1','2026-03-01 08:05','ana','login'),(3,'D1','2026-03-01 08:10','ana','like'),(4,'D2','2026-03-01 09:00','ana','view'),
 (5,'D3','2026-03-01 10:00','ben','login'),(6,'D3','2026-03-01 10:05','ben','view'),(7,'D3','2026-03-01 10:30',null,'view'),(8,'D3','2026-03-01 12:00','cleo','login'),(9,'D3','2026-03-01 12:05','cleo','like'),(10,'D3','2026-03-01 12:30',null,'view'),(11,'D4','2026-03-01 13:00',null,'view'),(12,'D4','2026-03-01 13:05',null,'view');
create table post(post text, author text); insert into post values ('X1','ana'),('X2','ben');
create table reaction(post text, member text); insert into reaction values ('X1','ben'),('X1','cleo'),('X1','dan');
create table comment(post text, member text); insert into comment values ('X1','ben'),('X1','ben'),('X2','ana');
-- @name wrong_active
-- @expect [[6]]
select count(distinct coalesce(member, device)) as "active people" from action;
-- @name stitched
-- @expect [[1, "D1", "08:00", null, "ana"], [7, "D3", "10:30", null, "ben"], [10, "D3", "12:30", null, "cleo"], [11, "D4", "13:00", null, null], [12, "D4", "13:05", null, null]]
create table stitched as
select *, coalesce(last_value(member ignore nulls) over (partition by device order by ts, id rows between unbounded preceding and current row),
                   first_value(member ignore nulls) over (partition by device order by ts, id rows between current row and unbounded following)) as person from action;
select id, device, strftime(ts, '%H:%M') as at, member, person from stitched where member is null order by 1;
-- @name active
-- @expect [[3, 1, 3]]
select count(distinct person) as "known people", count(distinct device) filter (where person is null) as "unknown devices", count(*) filter (where member is null and person is not null) as "actions assigned" from stitched;
-- @name wrong_engagement
-- @expect [["X1", 6, 6], ["X2", 0, 1]]
select post, count(r.member) as reactions, count(c.member) as comments from post left join reaction r using (post) left join comment c using (post) group by 1 order by 1;
-- @name engagement
-- @expect [["X1", 3, 2, 3], ["X2", 0, 1, 1]]
select post, count(*) filter (where kind = 'reaction') as reactions, count(*) filter (where kind = 'comment') as comments, count(distinct member) as people
from (select post, member, 'reaction' as kind from reaction union all select post, member, 'comment' from comment) group by 1 order by 1;
