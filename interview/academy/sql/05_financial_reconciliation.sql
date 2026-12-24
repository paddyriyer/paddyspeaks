-- @name schema
create table payment(order_id text, currency text, amount decimal(12,2));
insert into payment values ('O1','USD',100),('O2','USD',80),('O3','USD',70),('O4','USD',25),('O6','USD',40);
create table settlement(settlement_id text, order_id text, currency text, amount decimal(12,2));
insert into settlement values ('T1','O1','USD',100),('T2','O2','USD',85),('T3','O3','USD',65),('T4','O5','USD',25),('T5','O6','USD',20),('T6','O6','USD',20);
-- @name grand_totals_match_perfectly
-- @expect [[315.0,315.0,0.0]]
select (select sum(amount) from payment), (select sum(amount) from settlement), (select sum(amount) from payment)-(select sum(amount) from settlement);
-- @name record_level_exceptions
-- @expect [["O2","AMOUNT_MISMATCH",-5.0],["O3","AMOUNT_MISMATCH",5.0],["O4","MISSING_IN_SETTLEMENT",25.0],["O5","MISSING_IN_PAYMENT",-25.0]]
with p as (select order_id,currency,sum(amount) amt from payment group by 1,2), s as (select order_id,currency,sum(amount) amt from settlement group by 1,2)
select coalesce(p.order_id,s.order_id), case when s.order_id is null then 'MISSING_IN_SETTLEMENT' when p.order_id is null then 'MISSING_IN_PAYMENT' else 'AMOUNT_MISMATCH' end, coalesce(p.amt,0)-coalesce(s.amt,0)
from p full join s on p.order_id=s.order_id and p.currency=s.currency where p.amt is distinct from s.amt order by 1;
-- @name gross_exposure_vs_net
-- @expect [[0.0,60.0,4]]
with p as (select order_id,sum(amount) amt from payment group by 1), s as (select order_id,sum(amount) amt from settlement group by 1), d as (select coalesce(p.amt,0)-coalesce(s.amt,0) v from p full join s using(order_id))
select sum(v), sum(abs(v)), cast(count(*) filter (where v<>0) as int) from d;
