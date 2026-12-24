-- @name schema
create table target(id text primary key, status text, version int, deleted boolean);
insert into target values ('A','new',1,false),('B','paid',5,false);
create table batch(id text, status text, version int, op text);
insert into batch values ('A','paid',2,'U'),('A','shipped',3,'U'),('B','new',4,'U'),('C','new',1,'I'),('D',null,2,'D');
-- @name more_than_one_match
-- @expect [["A", 2]]
select id, count(*) as source_rows from batch group by 1 having count(*) > 1;
-- @name reduced_source
-- @expect [["A", "shipped", 3, "U"], ["B", "new", 4, "U"], ["C", "new", 1, "I"], ["D", null, 2, "D"]]
select id, status, version, op from batch qualify row_number() over (partition by id order by version desc) = 1 order by 1;
-- @name wrong_no_version_guard
-- @expect [["A", "shipped", 3], ["B", "new", 4], ["C", "new", 1], ["D", null, 2]]
create table t1 as select * from target;
merge into t1 t using (select * from batch qualify row_number() over (partition by id order by version desc) = 1) s on t.id = s.id
when matched then update set status = s.status, version = s.version
when not matched then insert (id, status, version, deleted) values (s.id, s.status, s.version, false);
select id, status, version from t1 order by 1;
-- @name merge_once
-- @expect [["A", "shipped", 3, false], ["B", "paid", 5, false], ["C", "new", 1, false], ["D", null, 2, true]]
create table t2 as select * from target;
merge into t2 t using (select * from batch qualify row_number() over (partition by id order by version desc) = 1) s on t.id = s.id
when matched and s.version > t.version then update set status = s.status, version = s.version, deleted = (s.op = 'D')
when not matched then insert (id, status, version, deleted) values (s.id, s.status, s.version, s.op = 'D');
select id, status, version, deleted from t2 order by 1;
-- @name merge_replayed
-- @expect [["A", "shipped", 3, false], ["B", "paid", 5, false], ["C", "new", 1, false], ["D", null, 2, true]]
merge into t2 t using (select * from batch qualify row_number() over (partition by id order by version desc) = 1) s on t.id = s.id
when matched and s.version > t.version then update set status = s.status, version = s.version, deleted = (s.op = 'D')
when not matched then insert (id, status, version, deleted) values (s.id, s.status, s.version, s.op = 'D');
select id, status, version, deleted from t2 order by 1;
-- @name late_insert_after_delete
-- @expect [["D", null, 2, true]]
insert into batch values ('D','new',1,'I');
merge into t2 t using (select * from batch where id = 'D' and version = 1) s on t.id = s.id
when matched and s.version > t.version then update set status = s.status, version = s.version, deleted = (s.op = 'D')
when not matched then insert (id, status, version, deleted) values (s.id, s.status, s.version, s.op = 'D');
select id, status, version, deleted from t2 where id = 'D';
-- @name duckdb_picks_one_silently
-- @expect [["A", 1, true]]
create table t3 as select * from target where id = 'A';
merge into t3 t using (select * from batch where id = 'A') s on t.id = s.id when matched then update set status = s.status, version = s.version;
select id, count(*) as target_rows, max(version) < 3 as newest_version_lost from t3 group by 1;
