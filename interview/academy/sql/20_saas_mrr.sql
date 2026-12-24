-- @name schema
create table sub_version(subscription_id text, customer_id text, valid_from date, valid_to date, mrr decimal(12,2));
insert into sub_version values
 ('S1','C1','2026-01-05','2026-03-10',100),('S2','C1','2026-03-10',null,250),
 ('S3','C2','2026-01-10',null,200),
 ('S4','C3','2026-01-20','2026-02-15',80),('S5','C3','2026-04-03',null,80),
 ('S6','C4','2026-02-01','2026-03-01',300),('S6','C4','2026-03-01',null,240),
 ('S7','C5','2026-03-12',null,50);
create table invoice(invoice_id text, customer_id text, invoice_date date, amount decimal(12,2));
insert into invoice values ('I1','C1','2026-01-05',100),('I2','C2','2026-01-10',2400),('I3','C3','2026-01-20',80);
create table month_end(m date);
insert into month_end values ('2026-01-31'),('2026-02-28'),('2026-03-31'),('2026-04-30');
create view customer_month as
select m, customer_id, coalesce(sum(mrr) filter (where valid_from <= m and (valid_to is null or valid_to > m)), 0) mrr
from month_end cross join sub_version group by 1, 2;
-- @name wrong_invoiced_cash
-- @expect [["2026-01", 2580.0]]
select strftime(invoice_date, '%Y-%m') as "month", sum(amount) as "reported MRR" from invoice group by 1;
-- @name mrr_by_month
-- @expect [["2026-01", 380.0], ["2026-02", 600.0], ["2026-03", 740.0], ["2026-04", 820.0]]
select strftime(m, '%Y-%m') as "month", sum(mrr) as mrr from customer_month group by 1 order by 1;
-- @name wrong_subscription_grain_march
-- @expect [["churn", -100.0], ["contraction", -60.0], ["new", 300.0]]
with s as (
  select m, subscription_id, coalesce(sum(mrr) filter (where valid_from <= m and (valid_to is null or valid_to > m)), 0) mrr
  from month_end cross join sub_version group by 1, 2),
d as (select m, mrr, lag(mrr, 1, 0) over (partition by subscription_id order by m) prev from s)
select case when prev = 0 then 'new' when mrr = 0 then 'churn' when mrr > prev then 'expansion' else 'contraction' end as movement,
       sum(mrr - prev) as amount
from d where m = date '2026-03-31' and mrr <> prev group by 1 order by 1;
-- @name movements
-- @expect [["2026-01", "new", 3, 380.0], ["2026-02", "churn", 1, -80.0], ["2026-02", "new", 1, 300.0], ["2026-03", "contraction", 1, -60.0], ["2026-03", "expansion", 1, 150.0], ["2026-03", "new", 1, 50.0], ["2026-04", "reactivation", 1, 80.0]]
with d as (
  select m, customer_id, mrr,
         lag(mrr, 1, 0) over w as prev,
         coalesce(max(mrr) over (w rows between unbounded preceding and 1 preceding), 0) as best_before
  from customer_month window w as (partition by customer_id order by m))
select strftime(m, '%Y-%m') as "month",
       case when prev = 0 and best_before = 0 then 'new'
            when prev = 0 then 'reactivation'
            when mrr = 0  then 'churn'
            when mrr > prev then 'expansion' else 'contraction' end as movement,
       count(*) as customers, sum(mrr - prev) as amount
from d where mrr <> prev group by 1, 2 order by 1, 2;
-- @name retention_feb_to_mar
-- @expect [[600.0, 115.0, 90.0]]
select sum(a.mrr) as "February MRR",
       round(100.0 * sum(b.mrr) / sum(a.mrr), 1) as "net retention %",
       round(100.0 * sum(least(a.mrr, b.mrr)) / sum(a.mrr), 1) as "gross retention %"
from customer_month a join customer_month b using (customer_id)
where a.m = date '2026-02-28' and b.m = date '2026-03-31' and a.mrr > 0;
-- @name bridge_closes
-- @expect [[0]]
with t as (select m, sum(mrr) mrr from customer_month group by 1),
d as (select m, mrr - lag(mrr, 1, 0) over (partition by customer_id order by m) delta from customer_month)
select count(*) as "months where opening + movements <> closing" from (
  select t.m, t.mrr - lag(t.mrr, 1, 0) over (order by t.m) change, x.moved from t join (select m, sum(delta) moved from d group by 1) x using (m))
where change <> moved;
