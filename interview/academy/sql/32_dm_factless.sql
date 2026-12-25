-- @name schema
create table promo_coverage(promo text, store text, product text, valid_from date, valid_to date);
insert into promo_coverage values ('Spring','S1','P1','2026-03-01','2026-03-04'),('Spring','S1','P2','2026-03-01','2026-03-04'),('Spring','S2','P1','2026-03-01','2026-03-04'),('Spring','S2','P2','2026-03-01','2026-03-04'),('Spring','S2','P3','2026-03-01','2026-03-02');
create table sale(sale_date date, store text, product text, qty int);
insert into sale values ('2026-03-01','S1','P1',4),('2026-03-02','S1','P1',3),('2026-03-01','S2','P1',1),('2026-03-03','S2','P1',2),('2026-03-01','S2','P3',1),('2026-03-03','S2','P3',5);
create table stock(stock_date date, store text, product text, on_hand int);
insert into stock select d::date, store, product, case when store = 'S1' and product = 'P2' then 0 else 10 end
from generate_series(date '2026-03-01', date '2026-03-03', interval 1 day) t(d), (values ('S1','P1'),('S1','P2'),('S2','P1'),('S2','P2'),('S2','P3')) v(store, product);
-- @name wrong_from_sales
-- @expect [[3, 3, 16]]
select count(distinct (store, product)) as promoted_that_sold, count(distinct (store, product)) as promoted, cast(sum(qty) as int) as units from sale;
-- @name coverage_result
-- @expect [["S1", "P1", 7], ["S1", "P2", 0], ["S2", "P1", 3], ["S2", "P2", 0], ["S2", "P3", 1]]
select c.store, c.product, cast(coalesce(sum(s.qty), 0) as int) as units_on_promotion
from promo_coverage c
left join sale s on s.store = c.store and s.product = c.product
               and s.sale_date >= c.valid_from and s.sale_date < c.valid_to
group by 1, 2 order by 1, 2;
-- @name why_no_sale
-- @expect [["S1", "P1", 3, 3, 2], ["S1", "P2", 3, 0, 0], ["S2", "P1", 3, 3, 2], ["S2", "P2", 3, 3, 0], ["S2", "P3", 1, 1, 1]]
with day as (select store, product, unnest(generate_series(valid_from, valid_to - interval 1 day, interval 1 day))::date as d from promo_coverage),
     seen as (select d.*, coalesce(k.on_hand, 0) > 0 as in_stock, exists (from sale s where s.store = d.store and s.product = d.product and s.sale_date = d.d) as sold
              from day d left join stock k on k.store = d.store and k.product = d.product and k.stock_date = d.d)
select store, product, count(*) as days_covered, count(*) filter (in_stock) as days_in_stock, count(*) filter (sold) as days_sold from seen group by 1, 2 order by 1, 2;
-- @name sizes
-- @expect [[5, 13]]
select count(*) as range_rows, cast(sum(valid_to - valid_from) as int) as daily_rows from promo_coverage;
-- @name tests
-- @expect [["overlapping coverage", 0]]
select 'overlapping coverage' as test, count(*) as bad from promo_coverage a join promo_coverage b
on a.promo = b.promo and a.store = b.store and a.product = b.product and a.valid_from < b.valid_from and a.valid_to > b.valid_from;
