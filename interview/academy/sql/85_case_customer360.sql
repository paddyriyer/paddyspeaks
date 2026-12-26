-- @name schema
create table record(rec text, source text, name text, email text, phone text, city text, updated_on date);
insert into record values ('A1','shop','Mia Berg','mia@x.org',null,'Kiel','2025-01-10'),('A2','app',null,'mia@x.org','111','Bonn','2025-06-01'),('A3','crm','M. Berg',null,'111',null,'2025-09-01'),
 ('A4','shop','Tom Lind','info@firm.org','222','Ulm','2025-02-01'),('A5','crm','Eva Roth','info@firm.org','333','Ulm','2025-03-01'),('A6','app','Leo Falk','info@firm.org','444','Ulm','2025-04-01'),('A7','app','Leo Falk',null,'444','Jena','2025-08-01');
create table purchase(rec text, bought_on date, amount int); insert into purchase values ('A1','2025-01-12',100),('A2','2025-06-02',50),('A3','2025-09-02',30),('A4','2025-02-03',70),('A6','2025-04-05',20),('A7','2025-08-03',40);
create table household(rec text, home text, valid_from date, valid_to date); insert into household values ('A1','H1','2025-01-01','2025-06-01'),('A1','H2','2025-06-01','9999-12-31');
-- @name wrong_all_links
-- @expect [["A1", 3, "A1 A2 A3"], ["A4", 4, "A4 A5 A6 A7"]]
create table link_all as select a.rec, b.rec as other from record a join record b on a.email = b.email or a.phone = b.phone or a.rec = b.rec;
with recursive r(rec, root) as (select rec, rec from record union select l.other, r.root from r join link_all l using (rec))
select root as person, count(*) as records, string_agg(rec, ' ' order by rec) as members from (select rec, min(root) as root from r group by 1) group by 1 order by 1;
-- @name shared_values
-- @expect [["email", "info@firm.org", 3, 3]]
create table identifier as select rec, 'email' as kind, email as value from record where email is not null union all select rec, 'phone', phone from record where phone is not null;
create table usable as select kind, value from identifier i join record using (rec) group by 1, 2 having count(distinct name) <= 2;
select kind, value, count(*) as records, count(distinct name) as names from identifier join record using (rec) group by 1, 2 having count(distinct name) > 2;
-- @name people
-- @expect [["A1", 3, "A1 A2 A3"], ["A4", 1, "A4"], ["A5", 1, "A5"], ["A6", 2, "A6 A7"]]
create table person as
with recursive link as (select a.rec, b.rec as other from identifier a join usable using (kind, value) join identifier b using (kind, value)),
r(rec, root) as (select rec, rec from record union select l.other, r.root from r join link l using (rec)) select rec, min(root) as person from r group by 1;
select person, count(*) as records, string_agg(rec, ' ' order by rec) as members from person group by 1 order by 1;
-- @name wrong_latest_wins
-- @expect [["A1", "M. Berg"], ["A4", "Tom Lind"], ["A5", "Eva Roth"], ["A6", "Leo Falk"]]
select person, max_by(name, updated_on) filter (where name is not null) as name from record join person using (rec) group by 1 order by 1;
-- @name golden
-- @expect [["A1", "Mia Berg", "mia@x.org", "111", "Bonn"], ["A4", "Tom Lind", "info@firm.org", "222", "Ulm"], ["A5", "Eva Roth", "info@firm.org", "333", "Ulm"], ["A6", "Leo Falk", "info@firm.org", "444", "Jena"]]
select person, max_by(name, (case source when 'shop' then 3 when 'app' then 2 else 1 end, updated_on)) filter (where name is not null) as name, max_by(email, updated_on) filter (where email is not null) as email, max_by(phone, updated_on) filter (where phone is not null) as phone, max_by(city, updated_on) filter (where city is not null) as city
from record join person using (rec) group by 1 order by 1;
-- @name spend
-- @expect [["A1", 180, 3], ["A4", 70, 1], ["A6", 60, 2]]
select person, sum(amount) as spent, count(*) as purchases from purchase join person using (rec) group by 1 order by 1;
-- @name household_then
-- @expect [["H1", 100], ["H2", 80]]
with h as (select person, home, valid_from, valid_to from household join person using (rec))
select home, sum(amount) as spent from purchase join person using (rec) join h using (person) where bought_on >= valid_from and bought_on < valid_to group by 1 order by 1;
