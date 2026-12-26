-- @name schema
create table payment_event(payment_id text, kind text, day date, amount decimal(12,2));
insert into payment_event values ('P1','authorised','2026-03-01',100),('P1','captured','2026-03-02',60),('P1','captured','2026-03-03',40),('P1','refunded','2026-03-05',10),('P1','refunded','2026-03-06',15),
 ('P2','authorised','2026-03-01',50),('P3','authorised','2026-03-02',80),('P3','captured','2026-03-02',80),('P4','authorised','2026-03-03',30),('P4','captured','2026-03-03',30),
 ('P5','authorised','2026-03-05',45),('P5','captured','2026-03-06',45),('P7','authorised','2026-03-03',70),('P7','captured','2026-03-04',70);
create table settled(line int, payment_id text, day date, gross decimal(12,2), fee decimal(12,2));  -- the processor's file
insert into settled values (1,'P1','2026-03-03',60,1.20),(2,'P1','2026-03-04',40,0.80),(3,'P1','2026-03-06',-10,0),(4,'P1','2026-03-07',-15,0),(5,'P3','2026-03-03',80,1.60),
 (6,'P4','2026-03-04',35,0.70),(7,'P6','2026-03-04',65,1.30);
-- @name wrong_pivot_join
-- @expect [["P1", 200.0, 50.0]]
select c.payment_id as payment, sum(c.amount) as captured, sum(r.amount) as refunded
from payment_event c join payment_event r on r.payment_id = c.payment_id and r.kind = 'refunded' where c.kind = 'captured' group by 1;
-- @name payment_state
-- @expect [["P1", 100.0, 100.0, 25.0, 75.0], ["P2", 50.0, 0.0, 0.0, 0.0], ["P3", 80.0, 80.0, 0.0, 80.0], ["P4", 30.0, 30.0, 0.0, 30.0], ["P5", 45.0, 45.0, 0.0, 45.0], ["P7", 70.0, 70.0, 0.0, 70.0]]
create table state as
select payment_id, sum(amount) filter (where kind = 'authorised') as authorised, coalesce(sum(amount) filter (where kind = 'captured'), 0) as captured,
       coalesce(sum(amount) filter (where kind = 'refunded'), 0) as refunded, min(day) filter (where kind = 'captured') as captured_on from payment_event group by 1;
select payment_id as payment, authorised, captured, refunded, captured - refunded as net from state order by 1;
-- @name wrong_totals
-- @expect [["our captures minus refunds", 255.0], ["processor, gross", 255.0]]
select 'our captures minus refunds' as side, sum(captured - refunded) as amount from state where captured_on < '2026-03-06'
union all select 'processor, gross', sum(gross) from settled;
-- @name reconcile
-- @expect [["P4", 30.0, 35.0, "amount differs"], ["P5", 45.0, null, "on its way"], ["P6", null, 65.0, "unknown to us"], ["P7", 70.0, null, "missing at the processor"]]
select payment, ours, theirs, case when theirs is null and captured_on >= date '2026-03-06' then 'on its way' when theirs is null then 'missing at the processor'
       when ours is null then 'unknown to us' else 'amount differs' end as status
from (select payment_id as payment, captured - refunded as ours, captured_on from state where captured > 0)
full join (select payment_id as payment, sum(gross) as theirs from settled group by 1) using (payment)
where ours is distinct from theirs order by 1;
-- @name bank_amount
-- @expect [[255.0, 5.6, 249.4]]
select sum(gross) as gross, sum(fee) as fees, sum(gross) - sum(fee) as "paid to our bank" from settled;
