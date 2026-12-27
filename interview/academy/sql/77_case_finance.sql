-- @name schema
create table actual(day date, dept text, account text, amount decimal(12,2));
insert into actual values ('2026-03-02','Sales','travel',300),('2026-03-15','Sales','travel',500),('2026-03-20','Sales','software',200),('2026-03-05','Ops','software',900),('2026-03-28','Lab','travel',150);
create table budget(month text, dept text, amount decimal(12,2));
insert into budget values ('2026-03','Sales',1200),('2026-03','Ops',800),('2026-03','HR',400);
create table line_fx(line int, currency text, amount decimal(12,2)); insert into line_fx values (1,'EUR',100),(2,'USD',100);
create table rate(currency text, kind text, to_eur decimal(8,4)); insert into rate values ('EUR','plan',1),('EUR','actual',1),('USD','plan',0.90),('USD','actual',0.80);
-- @name wrong_join_lines
-- @expect [["Ops", 800.0, 900.0], ["Sales", 3600.0, 1000.0]]
select dept, sum(b.amount) as budget, sum(a.amount) as actual from actual a join budget b using (dept) where strftime(day, '%Y-%m') = month group by 1 order by 1;
-- @name budget_vs_actual
-- @expect [["HR", 400.0, 0.0, 400.0, "nothing booked"], ["Lab", 0.0, 150.0, -150.0, "no budget"], ["Ops", 800.0, 900.0, -100.0, "over"], ["Sales", 1200.0, 1000.0, 200.0, "within"]]
create table compared as
select month, dept, coalesce(b.amount, 0) as budget, coalesce(a.amount, 0) as actual, b.amount is null as unplanned
from budget b full join (select strftime(day, '%Y-%m') as month, dept, sum(amount) as amount from actual group by 1, 2) a using (month, dept);
select dept, budget, actual, budget - actual as "left", case when unplanned then 'no budget' when actual = 0 then 'nothing booked' when actual > budget then 'over' else 'within' end as status from compared order by 1;
-- @name totals
-- @expect [[2400.0, 2050.0, 2050.0, 85.4]]
select sum(budget) as budget, sum(actual) as actual, (select sum(amount) from actual) as ledger, round(100 * sum(actual) / sum(budget), 1) as "used %" from compared;
-- @name currency
-- @expect [[190.0, 180.0, -10.0]]
select sum(amount * p.to_eur) as "at plan rate", sum(amount * r.to_eur) as "at actual rate", sum(amount * (r.to_eur - p.to_eur)) as "effect of the rate"
from line_fx l join rate p on p.currency = l.currency and p.kind = 'plan' join rate r on r.currency = l.currency and r.kind = 'actual';
