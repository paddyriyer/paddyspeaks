-- @name schema
create table customer(customer_id int, region text);
insert into customer values (1,'West'),(2,'East'),(3,null),(4,'West');
create table orders(order_id int, customer_id int, status text, discount decimal(8,2));
insert into orders values (10,1,'paid',5),(11,1,'cancelled',null),(12,3,'paid',null),(13,null,'paid',10);
-- @name wrong_not_in
-- @expect []
select customer_id from customer where customer_id not in (select customer_id from orders) order by 1;
-- @name not_exists
-- @expect [[2], [4]]
select customer_id from customer c where not exists (select 1 from orders o where o.customer_id = c.customer_id) order by 1;
-- @name wrong_filter_after_left_join
-- @expect [[1, 1], [3, 1]]
select c.customer_id, count(o.order_id) as paid_orders
from customer c left join orders o on o.customer_id = c.customer_id
where o.status = 'paid' group by 1 order by 1;
-- @name filter_inside_on
-- @expect [[1, 1], [2, 0], [3, 1], [4, 0]]
select c.customer_id, count(o.order_id) as paid_orders
from customer c left join orders o on o.customer_id = c.customer_id and o.status = 'paid'
group by 1 order by 1;
-- @name wrong_not_equal
-- @expect [[2, "East"]]
select customer_id, region from customer where region <> 'West' order by 1;
-- @name not_equal_null_safe
-- @expect [[2, "East"], [3, null]]
select customer_id, region from customer where region is distinct from 'West' order by 1;
-- @name average_two_ways
-- @expect [[4, 2, 7.5, 3.75]]
select count(*) as orders, count(discount) as with_discount, avg(discount) as average_of_known, avg(coalesce(discount, 0)) as average_over_all from orders;
-- @name empty_sum
-- @expect [[null, 0]]
select sum(discount) as total, count(*) as orders_found from orders where status = 'refunded';
