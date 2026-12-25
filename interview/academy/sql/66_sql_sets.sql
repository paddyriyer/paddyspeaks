-- @name schema
create table done(person text, course text); insert into done values ('Ada','sql'),('Ada','python'),('Ada','spark'),('Ben','sql'),('Ben','spark'),('Ben','spark'),('Cy','sql'),('Cy','python'),('Di','art');
create table required(role text, course text); insert into required values ('analyst','sql'),('analyst','python');
create table person(name text); insert into person values ('Ada'),('Ben'),('Cy'),('Di');
create table a(id int, amount int); create table b(id int, amount int); insert into a values (1,10),(2,20),(2,20),(3,30); insert into b values (1,10),(2,20),(3,30),(3,30);
-- @name wrong_in
-- @expect [["Ada"], ["Ben"], ["Cy"]]
select distinct person from done where course in (select course from required where role = 'analyst') order by person;
-- @name wrong_count
-- @expect [["Ada"], ["Ben"], ["Cy"]]
insert into done values ('Ben','sql');
select person from done join required using (course) where role = 'analyst' group by person having count(*) = (select count(*) from required where role = 'analyst') order by person;
-- @name division_count
-- @expect [["Ada"], ["Cy"]]
select person from done join required using (course) where role = 'analyst' group by person having count(distinct course) = (select count(distinct course) from required where role = 'analyst') order by person;
-- @name division_not_exists
-- @expect [["Ada"], ["Cy"]]
select name from person p where not exists (select 1 from required r where role = 'analyst' and not exists (select 1 from done d where d.person = p.name and d.course = r.course)) order by name;
-- @name exact_division
-- @expect [["Cy"]]
select person from done d left join required r on r.course = d.course and role = 'analyst' group by person
having count(distinct r.course) = (select count(*) from required where role = 'analyst') and count(*) = count(r.course) order by person;
-- @name empty_requirement
-- @expect [["not exists", 4], ["count", 0]]
select 'not exists' as written_with, count(*) as people from person p where not exists (select 1 from required r where role = 'guest' and not exists (select 1 from done d where d.person = p.name and d.course = r.course))
union all select 'count', count(*) from (select person from done join required using (course) where role = 'guest' group by person having count(distinct course) = 0) order by people desc;
-- @name wrong_except
-- @expect [[0]]
select count(*) as differences from ((select * from a except select * from b) union all (select * from b except select * from a));
-- @name except_all
-- @expect [["only in a", 2, 20], ["only in b", 3, 30]]
select 'only in a' as side, * from (select * from a except all select * from b) union all select 'only in b', * from (select * from b except all select * from a) order by side;
