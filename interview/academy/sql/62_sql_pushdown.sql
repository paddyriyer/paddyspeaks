-- @name schema
create table price(product text, day date, price int);
insert into price values ('pen',date '2026-01-30',10),('pen',date '2026-02-02',12),('pen',date '2026-02-05',11),('ink',date '2026-02-03',5),('ink',date '2026-02-09',7);
create table customer(id int, name text); create table orders(id int, customer_id int, day date);
insert into customer values (1,'Ada'),(2,'Ben'),(3,'Cy'); insert into orders values (1,1,date '2026-02-03'),(2,2,date '2025-12-01');
-- @name wrong_filter_before_window
-- @expect [["ink", "2026-02-03", null], ["ink", "2026-02-09", 2], ["pen", "2026-02-02", null], ["pen", "2026-02-05", -1]]
select product, day, price - lag(price) over (partition by product order by day) as change from price where day >= date '2026-02-01' order by product, day;
-- @name filter_after_window
-- @expect [["ink", "2026-02-03", null], ["ink", "2026-02-09", 2], ["pen", "2026-02-02", 2], ["pen", "2026-02-05", -1]]
select product, day, change from (select product, day, price - lag(price) over (partition by product order by day) as change from price) where day >= date '2026-02-01' order by product, day;
-- @name bounded_read
-- @expect [["ink", "2026-02-03", null], ["ink", "2026-02-09", 2], ["pen", "2026-02-02", 2], ["pen", "2026-02-05", -1]]
select product, day, change from (select product, day, price - lag(price) over (partition by product order by day) as change from price where day >= date '2026-02-01' - interval 31 day) where day >= date '2026-02-01' order by product, day;
-- @name partition_key_is_safe
-- @expect [["pen", "2026-01-30", null], ["pen", "2026-02-02", 2], ["pen", "2026-02-05", -1]]
select product, day, price - lag(price) over (partition by product order by day) as change from price where product = 'pen' order by day;
-- @name wrong_where_on_right_side
-- @expect [["Ada", 1]]
select name, o.id as order_id from customer c left join orders o on o.customer_id = c.id where o.day >= date '2026-01-01' order by name;
-- @name filter_in_on
-- @expect [["Ada", 1], ["Ben", null], ["Cy", null]]
select name, o.id as order_id from customer c left join orders o on o.customer_id = c.id and o.day >= date '2026-01-01' order by name;
