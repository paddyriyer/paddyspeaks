-- @name schema
create table old_sales(id int, customer text, sold_at timestamp, amount double, note text); create table new_sales(id int, customer text, sold_at timestamp, amount decimal(12,2), note text);
insert into old_sales values (1,'ana','2026-03-01 10:00',10.10,''),(2,'ben','2026-03-02 00:30',20.25,'gift'),(3,'cleo','2026-03-02 09:00',30.004,'x'),(4,'dan','2026-03-02 10:00',40,null),(5,'eva','2026-03-03 11:00',50,'y'),(6,'fay','2026-03-03 12:00',60,'z');
insert into new_sales values (1,'ana','2026-03-01 09:00',10.10,null),(2,'ben','2026-03-01 23:30',20.25,'gift'),(3,'cleo','2026-03-02 08:00',30.00,'x'),(4,'dan','2026-03-02 09:00',44,null),(5,'eva','2026-03-03 10:00',50,'y'),(7,'gil','2026-03-03 13:00',56,'n');
-- @name wrong_totals
-- @expect [["old", 6, 210.35], ["new", 6, 210.35]]
select 'old' as system, count(*) as "rows", round(sum(amount), 2) as amount from old_sales union all select 'new', count(*), round(sum(amount), 2) from new_sales;
-- @name wrong_strict
-- @expect [[7]]
select count(*) as "rows that differ" from old_sales o full join new_sales n using (id) where (o.customer, o.sold_at, o.amount, o.note) is distinct from (n.customer, n.sold_at, n.amount, n.note);
-- @name classified
-- @expect [["amount differs", 1, "4"], ["explained: UTC only", 2, "2 5"], ["explained: empty text", 1, "1"], ["explained: rounding", 1, "3"], ["missing in new", 1, "6"], ["only in new", 1, "7"]]
create table diff as
select id, case when n.customer is null then 'missing in new' when o.customer is null then 'only in new' when abs(o.amount - n.amount) >= 0.005 then 'amount differs' when o.customer <> n.customer or o.sold_at <> n.sold_at + interval 1 hour then 'other field differs'
  when coalesce(o.note, '') <> coalesce(n.note, '') then 'note differs' when o.amount <> n.amount then 'explained: rounding' when o.note = '' and n.note is null then 'explained: empty text' else 'explained: UTC only' end as finding, o.amount as old_amount, n.amount as new_amount
from old_sales o full join new_sales n using (id);
select finding, count(*) as "rows", string_agg(id::text, ' ' order by id) as ids from diff group by 1 order by 1;
-- @name day_shift
-- @expect [["2026-03-01", 1, 2, 1], ["2026-03-02", 3, 2, 3], ["2026-03-03", 2, 2, 2]]
select strftime(d, '%Y-%m-%d') as day, sum(o) as old, sum(n) as new_utc, sum(l) as new_local from (select cast(sold_at as date) d, 1 o, 0 n, 0 l from old_sales union all select cast(sold_at as date), 0, 1, 0 from new_sales union all select cast(sold_at + interval 1 hour as date), 0, 0, 1 from new_sales) group by 1 order by 1;
