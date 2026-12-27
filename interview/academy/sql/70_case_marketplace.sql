-- @name schema
create table item(item_id text, seller text, sold_on date, amount decimal(12,2));
insert into item values ('I1','S1','2026-03-02',100),('I2','S1','2026-03-20',200),('I3','S2','2026-03-05',50),('I4','S2','2026-03-28',80);
create table refund(refund_id text, item_id text, refunded_on date, amount decimal(12,2));
insert into refund values ('R1','I1','2026-03-10',30),('R2','I1','2026-03-15',20),('R3','I4','2026-04-02',80);
create table commission(seller text, valid_from date, valid_to date, pct int);
insert into commission values ('S1','2026-01-01','2026-03-15',10),('S1','2026-03-15','9999-12-31',15),('S2','2026-01-01','9999-12-31',12);
create table payout(seller text, period text, amount decimal(12,2));
insert into payout values ('S1','2026-03',215.00),('S2','2026-03',114.40);
-- @name wrong_joined_refunds
-- @expect [["S1", 400.0, 50.0, 297.5], ["S2", 130.0, 80.0, 44.0]]
select i.seller, sum(i.amount) as sales, coalesce(sum(r.amount), 0) as refunds,
       round(sum(i.amount - coalesce(r.amount, 0)) * (1 - c.pct / 100.0), 2) as payout
from item i left join refund r using (item_id) join commission c on c.seller = i.seller and c.valid_to = date '9999-12-31'
group by i.seller, c.pct order by 1;
-- @name ledger
-- @expect [["I1", "sale", "2026-03-02", 100.0], ["I1", "commission", "2026-03-02", -10.0], ["I1", "refund", "2026-03-10", -30.0], ["I1", "commission returned", "2026-03-10", 3.0], ["I1", "refund", "2026-03-15", -20.0], ["I1", "commission returned", "2026-03-15", 2.0], ["I2", "sale", "2026-03-20", 200.0], ["I2", "commission", "2026-03-20", -30.0]]
create table ledger as
with rated as (select i.*, c.pct from item i join commission c on c.seller = i.seller and i.sold_on >= c.valid_from and i.sold_on < c.valid_to)
select seller, item_id, sold_on as posted_on, 'sale' as kind, amount from rated
union all select seller, item_id, sold_on, 'commission', -round(amount * pct / 100, 2) from rated
union all select seller, item_id, refunded_on, 'refund', -r.amount from rated join refund r using (item_id)
union all select seller, item_id, refunded_on, 'commission returned', round(r.amount * pct / 100, 2) from rated join refund r using (item_id);
select item_id as item, kind, strftime(posted_on, '%Y-%m-%d') as posted, amount from ledger where seller = 'S1' order by item_id, posted_on, kind desc, amount;
-- @name payouts
-- @expect [["S1", "2026-03", 300.0, -50.0, -35.0, 215.0], ["S2", "2026-03", 130.0, 0.0, -15.6, 114.4], ["S2", "2026-04", null, -80.0, 9.6, -70.4]]
select seller, strftime(posted_on, '%Y-%m') as period, sum(amount) filter (where kind = 'sale') as sales,
       coalesce(sum(amount) filter (where kind = 'refund'), 0) as refunds,
       sum(amount) filter (where kind like 'commission%') as commission, sum(amount) as "due to seller"
from ledger group by 1, 2 order by 1, 2;
-- @name check_payouts
-- @expect [["S2", "2026-04", null, -70.4, null]]
select seller, period, p.amount as paid, l.due, p.amount - l.due as difference
from payout p full join (select seller, strftime(posted_on, '%Y-%m') as period, sum(amount) as due from ledger group by 1, 2) l using (seller, period)
where p.amount is distinct from l.due order by 1, 2;
