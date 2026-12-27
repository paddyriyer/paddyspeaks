-- @name schema
create table movement(product text, day date, kind text, qty int);
insert into movement values ('A','2026-03-01','count',30),('A','2026-03-01','sale',-10),('A','2026-03-02','sale',-10),('A','2026-03-03','sale',-10),
 ('A','2026-03-08','receipt',30),('A','2026-03-08','sale',-10),('A','2026-03-09','sale',-10),('A','2026-03-10','sale',-10),
 ('B','2026-03-01','count',100),('B','2026-03-02','sale',-6),('B','2026-03-05','sale',-6),('B','2026-03-09','sale',-8);
create table calendar as select cast(range as date) as day from range(timestamp '2026-03-01', timestamp '2026-03-11', interval 1 day);
-- @name wrong_days_with_rows
-- @expect [["A", 6, 2], ["B", 4, 0]]
select product, count(distinct day) as "days with a row", count(distinct day) filter (where stock <= 0) as "days empty" from
 (select *, sum(qty) over (partition by product order by day) as stock from movement) group by 1 order by 1;
-- @name daily_stock
-- @expect [["01 Mar", 0, 10, 20], ["02 Mar", 20, 10, 10], ["03 Mar", 10, 10, 0], ["04 Mar", 0, 0, 0], ["05 Mar", 0, 0, 0], ["06 Mar", 0, 0, 0], ["07 Mar", 0, 0, 0], ["08 Mar", 0, 10, 20], ["09 Mar", 20, 10, 10], ["10 Mar", 10, 10, 0]]
create table daily as
select product, day, coalesce(sum(m.qty), 0) as change, coalesce(-sum(m.qty) filter (where kind = 'sale'), 0) as sold,
       sum(coalesce(sum(m.qty), 0)) over (partition by product order by day) as closing
from (select distinct product from movement) cross join calendar left join movement m using (product, day) group by product, day;
select strftime(day, '%d %b') as day, closing - change as opening, sold, closing from daily where product = 'A' order by 1;
-- @name stockout_days
-- @expect [["A", 10, 4, 60], ["B", 10, 0, 20]]
select product, count(*) as days, count(*) filter (where closing <= 0 and sold = 0) as "days empty", sum(sold) as sold from daily group by 1 order by 1;
-- @name demand
-- @expect [["A", 6.0, 10.0, 30.0, 50.0], ["B", 2.0, 2.0, 10.0, 10.0]]
select product, round(sum(sold) / 10.0, 1) as "sold per day", round(1.0 * sum(sold) / count(*) filter (where not (closing <= 0 and sold = 0)), 1) as "sold per day with stock",
       ceil(sum(sold) / 10.0 * 5) as "reorder point, all days", ceil(1.0 * sum(sold) / count(*) filter (where not (closing <= 0 and sold = 0)) * 5) as "reorder point, days with stock"
from daily group by 1 order by 1;
