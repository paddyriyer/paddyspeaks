-- @name schema
create table posting(posting_id text, account_id text, value_date date, booked_at timestamp, amount decimal(12,2));
insert into posting values
 ('P1','A3','2026-02-20','2026-02-20 09:00',300),('P2','A1','2026-03-01','2026-03-01 09:00',1000),('P3','A2','2026-03-05','2026-03-05 09:00',500),
 ('P4','A1','2026-03-10','2026-03-10 09:00',-400),('P5','A1','2026-03-08','2026-04-02 11:00',-100);
create view balance_row as
select account_id, value_date, sum(sum(amount)) over (partition by account_id order by value_date) balance from posting group by 1, 2;
-- @name balance_rows
-- @expect [["A1", "2026-03-01", 1000.0], ["A1", "2026-03-08", 900.0], ["A1", "2026-03-10", 500.0], ["A2", "2026-03-05", 500.0], ["A3", "2026-02-20", 300.0]]
select account_id as account, value_date, balance from balance_row order by 1, 2;
-- @name wrong_sum_over_days
-- @expect [[2900.0]]
select sum(balance) as "March balance" from balance_row where value_date between date '2026-03-01' and date '2026-03-31';
-- @name wrong_last_date_only
-- @expect [[500.0]]
select sum(balance) as "March balance" from balance_row
where value_date = (select max(value_date) from balance_row where value_date <= date '2026-03-31');
-- @name month_end_now
-- @expect [["A1", 500.0], ["A2", 500.0], ["A3", 300.0]]
select account_id as account, arg_max(balance, value_date) as balance
from balance_row where value_date <= date '2026-03-31' group by 1 order by 1;
-- @name as_reported_vs_restated
-- @expect [["as reported on 1 April", 1400.0], ["as known today", 1300.0]]
select 'as reported on 1 April' as view, sum(amount) as "31 March balance" from posting
where value_date <= date '2026-03-31' and booked_at < timestamp '2026-04-02 00:00'
union all
select 'as known today', sum(amount) from posting where value_date <= date '2026-03-31';
-- @name wrong_average_of_rows
-- @expect [["A1", 800.0], ["A2", 500.0]]
select account_id as account, round(avg(balance), 2) as "average balance" from balance_row
where value_date between date '2026-03-01' and date '2026-03-31' group by 1 order by 1;
-- @name average_daily_balance
-- @expect [["A1", 638.71], ["A2", 435.48], ["A3", 300.0]]
with iv as (
  select account_id, balance, value_date as f, lead(value_date, 1, date '9999-12-31') over (partition by account_id order by value_date) as t from balance_row),
clipped as (
  select account_id, balance, greatest(f, date '2026-03-01') f, least(t, date '2026-04-01') t from iv where f < date '2026-04-01' and t > date '2026-03-01')
select account_id as account, round(sum(balance * date_diff('day', f, t)) / 31, 2) as "average daily balance"
from clipped group by 1 order by 1;
