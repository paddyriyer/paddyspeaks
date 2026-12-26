-- @name schema
create table bill(line int, service text, cluster text, team text, cents int);
insert into bill values (1,'storage',null,'ads',4000),(2,'compute','K1',null,10000),(3,'storage',null,'web',2000),(4,'network',null,null,1500),(5,'compute','K2','ml',5000);
create table usage(cluster text, team text, core_hours int); insert into usage values ('K1','ads',30),('K1','web',30),('K1','ml',10);
create table capacity(cluster text, core_hours int); insert into capacity values ('K1',100);
-- @name wrong_tagged_only
-- @expect [["ads", 40.0], ["ml", 50.0], ["web", 20.0]]
select team, sum(cents) / 100.0 as cost from bill where team is not null group by 1 order by 1;
-- @name wrong_usage_only
-- @expect [["ads", 42.86], ["ml", 14.29], ["web", 42.86]]
select u.team, round(sum(cents * 1.0 * core_hours / (select sum(core_hours) from usage u2 where u2.cluster = b.cluster)) / 100, 2) as "share of K1" from bill b join usage u using (cluster) group by 1 order by 1;
-- @name allocated
-- @expect [["ads", 40.0, 30.0, 70.0], ["idle", 0.0, 30.0, 30.0], ["ml", 50.0, 10.0, 60.0], ["not assigned", 15.0, 0.0, 15.0], ["web", 20.0, 30.0, 50.0]]
create table allocated as
with parts as (select cluster, team, core_hours from usage union all select cluster, 'idle', c.core_hours - sum(u.core_hours) from capacity c join usage u using (cluster) group by cluster, c.core_hours),
raw as (select line, p.team, cents, cents * core_hours // sum(core_hours) over w as part, (cents * core_hours) % sum(core_hours) over w as rest from bill join parts p using (cluster) where bill.team is null window w as (partition by line))
select line, coalesce(team, 'not assigned') as team, 'direct' as how, cents from bill where team is not null or cluster is null
union all select line, team, 'shared', part + case when row_number() over (partition by line order by rest desc, team) <= cents - sum(part) over (partition by line) then 1 else 0 end from raw;
select team, coalesce(sum(cents) filter (where how = 'direct'), 0) / 100.0 as direct, coalesce(sum(cents) filter (where how = 'shared'), 0) / 100.0 as shared, sum(cents) / 100.0 as total from allocated group by 1 order by 1;
-- @name check
-- @expect [[225.0, 225.0, 110.0]]
select (select sum(cents) from bill) / 100.0 as bill, (select sum(cents) from allocated) / 100.0 as allocated, (select sum(cents) from bill where team is not null) / 100.0 as "tagged only";
