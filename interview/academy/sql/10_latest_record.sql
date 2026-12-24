-- @name schema
create table address(row_id int, customer_id text, city text, phone text, updated_at timestamp, source_seq int, loaded_at timestamp);
insert into address values
 (1,'C1','Oslo','111','2026-03-01 09:00',101,'2026-03-01 10:00'),
 (2,'C1','Bergen',null,'2026-03-05 09:00',140,'2026-03-05 10:00'),
 (3,'C2','Lima','222','2026-03-02 09:00',110,'2026-03-02 10:00'),
 (4,'C2','Cusco','333','2026-03-02 09:00',111,'2026-03-02 10:00'),
 (5,'C3','Pune','444','2026-03-04 09:00',130,'2026-03-04 10:00'),
 (6,'C3','Delhi','555','2026-03-03 09:00',120,'2026-03-06 10:00'),
 (7,'C1','Bergen',null,'2026-03-05 09:00',140,'2026-03-06 10:00');
-- @name wrong_max_per_column
-- @expect [["C1", "Oslo", "111", "2026-03-05 09:00:00"], ["C2", "Lima", "333", "2026-03-02 09:00:00"], ["C3", "Pune", "555", "2026-03-04 09:00:00"]]
select customer_id, max(city) as city, max(phone) as phone, max(updated_at) as updated_at from address group by 1 order by 1;
-- @name wrong_join_to_max
-- @expect [["C1", "Bergen", 2], ["C1", "Bergen", 7], ["C2", "Lima", 3], ["C2", "Cusco", 4], ["C3", "Pune", 5]]
select a.customer_id, a.city, a.row_id from address a
join (select customer_id, max(updated_at) as m from address group by 1) t on t.customer_id = a.customer_id and t.m = a.updated_at
order by a.customer_id, a.row_id;
-- @name wrong_latest_load
-- @expect [["C1", "Bergen"], ["C2", "Cusco"], ["C3", "Delhi"]]
select customer_id, city from address
qualify row_number() over (partition by customer_id order by loaded_at desc, source_seq desc) = 1 order by 1;
-- @name latest
-- @expect [["C1", "Bergen", null, 140], ["C2", "Cusco", "333", 111], ["C3", "Pune", "444", 130]]
select customer_id, city, phone, source_seq from address
qualify row_number() over (partition by customer_id order by source_seq desc, loaded_at desc, row_id desc) = 1
order by 1;
-- @name conflict_check
-- @expect [["C2", "2026-03-02 09:00:00", 2]]
select customer_id, updated_at, count(distinct source_seq) as versions from address group by 1, 2 having count(distinct source_seq) > 1;
