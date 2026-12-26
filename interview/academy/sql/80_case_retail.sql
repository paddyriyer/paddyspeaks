-- @name schema
create table orders(order_id text, ordered_on date, channel text, shipping_fee decimal(12,2));
insert into orders values ('O1','2026-03-01','web',6),('O2','2026-03-02','store',0),('O3','2026-03-30','web',5),('O4','2026-03-31','web',5);
create table order_line(order_id text, line int, product text, qty int, price decimal(12,2));
insert into order_line values ('O1',1,'shoes',2,50),('O1',2,'socks',1,20),('O2',1,'shoes',1,50),('O3',1,'coat',1,120),('O4',1,'socks',3,20);
create table shipment(order_id text, line int, shipped_on date, qty int);
insert into shipment values ('O1',1,'2026-03-02',1),('O1',1,'2026-03-05',1),('O1',2,'2026-03-02',1),('O2',1,'2026-03-02',1),('O3',1,'2026-04-02',1);
create table refund(refund_id text, order_id text, line int, refunded_on date, channel text, qty int, amount decimal(12,2));
insert into refund values ('R1','O1',1,'2026-03-10','store',1,50),('R2','O1',1,'2026-03-12','web',1,45),('R3','O3',1,'2026-04-20','store',1,120);
-- @name wrong_everything_joined
-- @expect [[650.0, 390.0, 310.0, 40.0]]
select sum(l.qty * l.price) as ordered, sum(s.qty * l.price) as shipped, sum(r.amount) as refunded, sum(o.shipping_fee) as shipping
from orders o join order_line l using (order_id) left join shipment s using (order_id, line) left join refund r using (order_id, line);
-- @name order_events
-- @expect [["2026-03", 350.0, 170.0, 95.0, 75.0], ["2026-04", 0.0, 120.0, 120.0, 0.0]]
create table sales_event as
select ordered_on as day, o.channel, l.product, 'ordered' as kind, l.qty, l.qty * l.price as amount from orders o join order_line l using (order_id)
union all select shipped_on, o.channel, l.product, 'shipped', s.qty, s.qty * l.price from shipment s join order_line l using (order_id, line) join orders o using (order_id)
union all select refunded_on, r.channel, l.product, 'refunded', r.qty, r.amount from refund r join order_line l using (order_id, line);
create table order_fee as select ordered_on as day, channel, shipping_fee as fee from orders;
select strftime(day, '%Y-%m') as month, coalesce(sum(amount) filter (where kind = 'ordered'), 0) as ordered, sum(amount) filter (where kind = 'shipped') as shipped,
       sum(amount) filter (where kind = 'refunded') as refunded, sum(case kind when 'shipped' then amount when 'refunded' then -amount end) as "net sales" from sales_event group by 1 order by 1;
-- @name by_channel
-- @expect [["store", 50.0, 170.0], ["web", 240.0, 45.0]]
select channel, sum(amount) filter (where kind = 'shipped') as shipped, sum(amount) filter (where kind = 'refunded') as refunded from sales_event group by 1 order by 1;
-- @name returns_by_origin
-- @expect [["web", 215.0, 170.0]]
select o.channel as "sold in", sum(r.amount) as refunded, sum(r.amount) filter (where r.channel <> o.channel) as "returned elsewhere" from refund r join orders o using (order_id) group by 1 order by 1;
-- @name open_orders
-- @expect [["O4", "socks", 3, 0]]
select l.order_id as "order", l.product, l.qty as ordered, coalesce(sum(s.qty), 0) as shipped from order_line l left join shipment s using (order_id, line) group by l.order_id, l.line, l.product, l.qty having coalesce(sum(s.qty), 0) < l.qty order by 1;
