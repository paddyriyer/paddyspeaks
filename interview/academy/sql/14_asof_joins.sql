-- @name schema
create table payment(pay_id text, ccy text, paid_at timestamp, amount decimal(12,2));
insert into payment values ('P1','EUR','2026-03-02 10:00',100),('P2','EUR','2026-03-02 12:00',100),('P3','EUR','2026-03-08 09:00',100),
 ('P4','GBP','2026-03-02 08:00',100),('P5','JPY','2026-03-02 10:00',100);
create table rate(ccy text, valid_from timestamp, published_at timestamp, usd decimal(12,4));
insert into rate values ('EUR','2026-03-01 00:00','2026-03-01 00:01',1.10),('EUR','2026-03-02 12:00','2026-03-02 12:01',1.20),
 ('EUR','2026-03-02 09:00','2026-03-02 18:00',1.15),('GBP','2026-03-02 09:00','2026-03-02 09:01',1.30);
-- @name wrong_same_day
-- @expect [["P1", 2, 235.0], ["P2", 2, 235.0], ["P3", 0, null], ["P4", 1, 130.0], ["P5", 0, null]]
select p.pay_id, count(r.usd) as rates_joined, sum(p.amount * r.usd) as usd from payment p
left join rate r on r.ccy = p.ccy and cast(r.valid_from as date) = cast(p.paid_at as date) group by 1 order by 1;
-- @name window_version
-- @expect [["P1", 1.15, "02 09:00", 1], ["P2", 1.2, "02 12:00", 0], ["P3", 1.2, "02 12:00", 141], ["P4", null, null, null], ["P5", null, null, null]]
select pay_id, usd as rate, strftime(valid_from, '%d %H:%M') as rate_from, date_diff('hour', valid_from, paid_at) as age_hours from (
  select p.pay_id, p.paid_at, r.valid_from, r.usd, row_number() over (partition by p.pay_id order by r.valid_from desc) as rn
  from payment p left join rate r on r.ccy = p.ccy and r.valid_from <= p.paid_at
) where rn = 1 order by pay_id;
-- @name asof_version
-- @expect [["P1", 1.15, "02 09:00", 1], ["P2", 1.2, "02 12:00", 0], ["P3", 1.2, "02 12:00", 141], ["P4", null, null, null], ["P5", null, null, null]]
select p.pay_id, r.usd as rate, strftime(r.valid_from, '%d %H:%M') as rate_from, date_diff('hour', r.valid_from, p.paid_at) as age_hours
from payment p asof left join rate r on r.ccy = p.ccy and r.valid_from <= p.paid_at order by p.pay_id;
-- @name as_known_then
-- @expect [["P1", 1.1, "01 00:00"], ["P2", 1.1, "01 00:00"], ["P3", 1.2, "02 12:00"], ["P4", null, null], ["P5", null, null]]
select pay_id, usd as rate, strftime(valid_from, '%d %H:%M') as rate_from from (
  select p.pay_id, r.valid_from, r.usd, row_number() over (partition by p.pay_id order by r.valid_from desc) as rn
  from payment p left join rate r on r.ccy = p.ccy and r.valid_from <= p.paid_at and r.published_at <= p.paid_at
) where rn = 1 order by pay_id;
-- @name with_age_limit
-- @expect [["P1", 1.15, "ok"], ["P2", 1.2, "ok"], ["P3", null, "too old"], ["P4", null, "no rate"], ["P5", null, "no rate"]]
select p.pay_id, case when p.paid_at - r.valid_from <= interval 72 hour then r.usd end as rate,
       case when r.usd is null then 'no rate' when p.paid_at - r.valid_from > interval 72 hour then 'too old' else 'ok' end as status
from payment p asof left join rate r on r.ccy = p.ccy and r.valid_from <= p.paid_at order by p.pay_id;
-- @name range_table
-- @expect []
select p.pay_id, count(*) as matches from payment p left join (
  select ccy, usd, valid_from, coalesce(lead(valid_from) over (partition by ccy order by valid_from), timestamp '9999-12-31') as valid_to from rate
) r on r.ccy = p.ccy and p.paid_at >= r.valid_from and p.paid_at < r.valid_to group by 1 having count(*) > 1;
-- @name wrong_between
-- @expect [["P2", 2]]
select p.pay_id, count(*) as matches from payment p join (
  select ccy, usd, valid_from, coalesce(lead(valid_from) over (partition by ccy order by valid_from), timestamp '9999-12-31') as valid_to from rate
) r on r.ccy = p.ccy and p.paid_at between r.valid_from and r.valid_to group by 1 having count(*) > 1;
