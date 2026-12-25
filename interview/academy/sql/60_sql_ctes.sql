-- @name schema
create table customer(id int, name text); create table orders(id int, customer_id int, amount int, status text);
insert into customer values (1,'Ada'),(2,'Ben'),(3,'Cy'); insert into orders values (1,1,50,'paid'),(2,1,70,'paid'),(3,2,30,'open'),(4,1,20,'open');
-- @name correlated
-- @expect [["Ada", 2], ["Ben", 0], ["Cy", 0]]
select name, (select count(*) from orders o where o.customer_id = c.id and status = 'paid') as paid_orders from customer c order by name;
-- @name wrong_inner_join
-- @expect [["Ada", 2]]
select name, count(*) as paid_orders from customer c join orders o on o.customer_id = c.id where status = 'paid' group by name order by name;
-- @name wrong_left_join
-- @expect [["Ada", 2], ["Ben", 1], ["Cy", 1]]
select name, count(*) as paid_orders from customer c left join orders o on o.customer_id = c.id and status = 'paid' group by name order by name;
-- @name right_join
-- @expect [["Ada", 2], ["Ben", 0], ["Cy", 0]]
with paid as (select customer_id, count(*) as n from orders where status = 'paid' group by customer_id)
select name, coalesce(n, 0) as paid_orders from customer c left join paid on customer_id = c.id order by name;
-- @name above_average
-- @expect [["Ada", 140]]
with per_customer as (select customer_id, sum(amount) as total from orders group by customer_id)
select name, total from per_customer join customer on id = customer_id where total > (select avg(total) from per_customer) order by name;
