-- @name schema
create table sale(id int, product text, amount int); insert into sale values (1,'pen',10),(2,'pen',30),(3,'ink',20);
create table wrong as select product, sum(amount) as amount, max(amount) as highest from sale group by product;
create table mv as select product, count(*) as n, sum(amount) as amount from sale group by product;
create table change(sign int, id int, product text, amount int);
insert into change values (-1,2,'pen',30),(1,2,'pen',25),(-1,3,'ink',20),(1,4,'cap',40);
create table sale_after as select id, product, amount from sale where id not in (select id from change where sign = -1) union all select id, product, amount from change where sign = 1;
-- @name wrong_only_new_rows
-- @expect [["cap", 40, 40], ["ink", 20, 20], ["pen", 65, 30]]
select product, sum(amount) as amount, max(highest) as highest from (select product, amount, highest from wrong union all select product, amount, amount from change where sign = 1) group by product order by product;
-- @name truth
-- @expect [["cap", 1, 40, 40], ["pen", 2, 35, 25]]
select product, count(*) as n, sum(amount) as amount, max(amount) as highest from sale_after group by product order by product;
-- @name delta
-- @expect [["cap", 1, 40], ["ink", -1, -20], ["pen", 0, -5]]
create table delta as select product, sum(sign) as n, sum(sign * amount) as amount from change group by product;
select * from delta order by product;
-- @name apply
-- @expect [["cap", 1, 40], ["pen", 2, 35]]
merge into mv using delta d on mv.product = d.product
when matched and mv.n + d.n = 0 then delete
when matched then update set n = mv.n + d.n, amount = mv.amount + d.amount
when not matched then insert values (d.product, d.n, d.amount);
select * from mv order by product;
-- @name check
-- @expect [[0]]
select count(*) as differences from (select product, n, amount from mv except select product, count(*), sum(amount) from sale_after group by product);
