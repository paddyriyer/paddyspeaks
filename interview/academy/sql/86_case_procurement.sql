-- @name schema
create table po_line(po text, line int, qty int, price decimal(12,2)); insert into po_line values ('P1',1,100,10),('P2',1,50,20),('P3',1,10,200),('P4',1,40,5),('P5',1,20,30);
create table receipt(po text, line int, received_on date, qty int); insert into receipt values ('P1',1,'2026-03-02',60),('P1',1,'2026-03-09',40),('P2',1,'2026-03-03',50),('P4',1,'2026-03-04',30),('P5',1,'2026-03-05',20);
create table invoice(invoice text, supplier text, po text, line int, invoiced_on date, qty int, price decimal(12,2));
insert into invoice values ('N1','S1','P1',1,'2026-03-05',60,10),('N2','S1','P1',1,'2026-03-10',40,10),('N3','S2','P2',1,'2026-03-05',50,22),('N4','S3','P3',1,'2026-03-06',10,200),('N5','S4','P4',1,'2026-03-07',40,5),('N6','S5','P5',1,'2026-03-08',20,30),('N-6','S5','P5',1,'2026-03-12',20,30);
-- @name wrong_joined
-- @expect [["P1", 200, 200], ["P2", 50, 50], ["P5", 40, 40]]
select po, sum(r.qty) as received, sum(i.qty) as invoiced from po_line p left join receipt r using (po, line) left join invoice i using (po, line) where po in ('P1', 'P2', 'P5') group by 1 order by 1;
-- @name three_way
-- @expect [["P1", 100, 100, 100, "pay"], ["P2", 50, 50, 50, "price too high"], ["P3", 10, 0, 10, "invoiced, not received"], ["P4", 40, 30, 40, "invoiced, not received"], ["P5", 20, 20, 40, "invoiced more than ordered"]]
create table matched as
select p.po, p.line, p.qty as ordered, p.price, coalesce(r.qty, 0) as received, coalesce(i.qty, 0) as invoiced, i.amount, i.top_price
from po_line p left join (select po, line, sum(qty) as qty from receipt group by 1, 2) r using (po, line) left join (select po, line, sum(qty) as qty, sum(qty * price) as amount, max(price) as top_price from invoice group by 1, 2) i using (po, line);
select po, ordered, received, invoiced, case when invoiced > ordered then 'invoiced more than ordered' when invoiced > received then 'invoiced, not received' when top_price > price * 1.02 then 'price too high'
       when invoiced < received then 'invoice is missing' else 'pay' end as decision from matched order by 1;
-- @name amounts
-- @expect [[5500.0, 1000.0, 0.0]]
select sum(amount) as invoiced, sum(amount) filter (where invoiced <= received and top_price <= price * 1.02) as "can be paid", sum(greatest(received - invoiced, 0) * price) as "received, not invoiced" from matched;
-- @name double_invoices
-- @expect [["N6", "N-6", "S5", 600.0, 4]]
select a.invoice as first, b.invoice as again, a.supplier, a.qty * a.price as amount, date_diff('day', a.invoiced_on, b.invoiced_on) as "days later"
from invoice a join invoice b on a.supplier = b.supplier and a.qty * a.price = b.qty * b.price and (a.invoiced_on, a.invoice) < (b.invoiced_on, b.invoice) and b.invoiced_on <= a.invoiced_on + 30;
