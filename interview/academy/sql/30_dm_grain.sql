-- @name schema
create table orders(order_id text primary key, restaurant text, trip_id text, delivery_fee decimal(10,2));
insert into orders values ('O1','Roma','T1',5.00),('O2','Roma','T1',4.00),('O3','Seoul','T2',6.00);
create table order_item(order_id text, line_no int, dish text, amount decimal(10,2), primary key(order_id, line_no));
insert into order_item values ('O1',1,'pizza',10.00),('O1',2,'salad',10.00),('O1',3,'pizza',10.00),('O2',1,'pasta',20.00),('O3',1,'bibimbap',15.00),('O3',2,'tea',5.00);
create table trip(trip_id text primary key, courier text, courier_cost decimal(10,2));
insert into trip values ('T1','Ana',7.00),('T2','Ben',6.50);
-- @name wrong_fee_on_every_line
-- @expect [["Roma", 4, 50.0, 19.0], ["Seoul", 2, 20.0, 12.0]]
select restaurant, count(*) as rows, sum(amount) as food, sum(delivery_fee) as fees from order_item join orders using (order_id) group by 1 order by 1;
-- @name correct_two_facts
-- @expect [["Roma", 50.0, 9.0], ["Seoul", 20.0, 6.0]]
with food as (select restaurant, sum(amount) as food from order_item join orders using (order_id) group by 1),
     fee as (select restaurant, sum(delivery_fee) as fees from orders group by 1)
select restaurant, food, fees from food full join fee using (restaurant) order by 1;
-- @name wrong_rounding
-- @expect [["O1", 5.0, 5.01], ["O2", 4.0, 4.0], ["O3", 6.0, 6.0]]
select order_id, delivery_fee as fee, sum(round(delivery_fee * amount / order_total, 2)) as allocated
from (select *, sum(amount) over (partition by order_id) as order_total from order_item) join orders using (order_id) group by all order by 1;
-- @name allocated
-- @expect [["O1", 1, "pizza", 10.0, 1.67], ["O1", 2, "salad", 10.0, 1.66], ["O1", 3, "pizza", 10.0, 1.67], ["O2", 1, "pasta", 20.0, 4.0], ["O3", 1, "bibimbap", 15.0, 4.5], ["O3", 2, "tea", 5.0, 1.5]]
create view order_line_fee as
with running as (
  select i.*, o.delivery_fee, sum(amount) over (partition by i.order_id) as order_total,
         sum(amount) over (partition by i.order_id order by line_no) as so_far
  from order_item i join orders o using (order_id))
select order_id, line_no, dish, amount,
       cast(round(delivery_fee * so_far / order_total, 2) - round(delivery_fee * (so_far - amount) / order_total, 2) as decimal(10,2)) as fee_share
from running;
select * from order_line_fee order by order_id, line_no;
-- @name tests
-- @expect [["orders whose shares miss the fee", 0], ["duplicate order lines", 0]]
select 'orders whose shares miss the fee' as test, count(*) as bad
from (select order_id from order_line_fee join orders using (order_id) group by order_id, delivery_fee having sum(fee_share) <> delivery_fee)
union all select 'duplicate order lines', count(*) from (select 1 from order_line_fee group by order_id, line_no having count(*) > 1);
