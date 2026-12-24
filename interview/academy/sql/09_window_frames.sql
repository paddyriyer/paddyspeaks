-- @name schema
create table sale(sale_id int, sold_on date, amount int);
insert into sale values (1,'2026-03-01',100),(2,'2026-03-02',50),(3,'2026-03-02',30),(4,'2026-03-05',20),(5,'2026-03-10',60);
-- @name wrong_default_frame
-- @expect [[1, "2026-03-01", 100, 100], [2, "2026-03-02", 50, 180], [3, "2026-03-02", 30, 180], [4, "2026-03-05", 20, 200], [5, "2026-03-10", 60, 260]]
select sale_id, sold_on, amount, sum(amount) over (order by sold_on) as running_total from sale order by sale_id;
-- @name rows_frame
-- @expect [[1, "2026-03-01", 100, 100], [2, "2026-03-02", 50, 150], [3, "2026-03-02", 30, 180], [4, "2026-03-05", 20, 200], [5, "2026-03-10", 60, 260]]
select sale_id, sold_on, amount,
       sum(amount) over (order by sold_on, sale_id rows between unbounded preceding and current row) as running_total
from sale order by sale_id;
-- @name rows_or_days
-- @expect [["2026-03-01", 100, 100, 100], ["2026-03-02", 80, 180, 180], ["2026-03-05", 20, 200, 200], ["2026-03-10", 60, 260, 80]]
with d as (select sold_on, sum(amount) as amount from sale group by 1)
select sold_on, amount,
       sum(amount) over (order by sold_on rows between 6 preceding and current row) as last_7_rows,
       sum(amount) over (order by sold_on range between interval 6 day preceding and current row) as last_7_days
from d order by 1;
-- @name wrong_last_value
-- @expect [[1, 100, 1], [2, 50, 2], [3, 30, 3], [4, 20, 4], [5, 60, 5]]
select sale_id, amount, last_value(sale_id) over (order by sold_on, sale_id) as last_sale from sale order by 1;
-- @name last_value_full_frame
-- @expect [[1, 100, 5], [2, 50, 5], [3, 30, 5], [4, 20, 5], [5, 60, 5]]
select sale_id, amount, last_value(sale_id) over (order by sold_on, sale_id rows between unbounded preceding and unbounded following) as last_sale from sale order by 1;
-- @name three_ranks
-- @expect [["Ana", 900, 1, 1, 1], ["Ben", 700, 2, 2, 2], ["Cy", 700, 3, 2, 2], ["Dee", 500, 4, 4, 3]]
with s(rep, revenue) as (values ('Ana',900),('Ben',700),('Cy',700),('Dee',500))
select rep, revenue, row_number() over (order by revenue desc, rep) as row_number, rank() over (order by revenue desc) as rank,
       dense_rank() over (order by revenue desc) as dense_rank from s order by 3;
