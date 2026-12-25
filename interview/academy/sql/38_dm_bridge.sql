-- @name schema
create table balance(balance_date date, account text, balance int);
insert into balance values ('2026-01-31','A1',1000),('2026-01-31','A2',500),('2026-02-28','A1',1200),('2026-02-28','A2',500);
create table customer(customer text primary key, region text);
insert into customer values ('Ada','West'),('Bo','West'),('Cy','East');
create table holder(account text, customer text, weight decimal(5,4), valid_from date, valid_to date);
insert into holder values ('A1','Ada',0.5,'2025-01-01','2026-02-10'),('A1','Bo',0.5,'2025-01-01','2026-02-10'),('A1','Ada',0.5,'2026-02-10','9999-12-31'),('A1','Cy',0.5,'2026-02-10','9999-12-31'),('A2','Ada',1,'2025-01-01','9999-12-31');
-- @name wrong_plain_join
-- @expect [["2026-01-31", 3500, 1500], ["2026-02-28", 4100, 1700]]
select cast(balance_date as text) as day, cast(sum(balance) as int) as joined, (select cast(sum(balance) as int) from balance x where x.balance_date = b.balance_date) as in_the_bank from balance b join (select distinct account, customer from holder) using (account) group by balance_date order by 1;
-- @name wrong_no_dates
-- @expect [["2026-01-31", 2500], ["2026-02-28", 2900]]
select cast(balance_date as text) as day, cast(sum(balance * weight) as int) as allocated from balance join holder using (account) group by 1 order by 1;
-- @name allocated
-- @expect [["Ada", 1000, 1100, 1700], ["Bo", 500, null, null], ["Cy", null, 600, 1200]]
create view held as
select b.balance_date, b.account, h.customer, c.region, b.balance, h.weight
from balance b join holder h on h.account = b.account and balance_date >= valid_from and balance_date < valid_to
join customer c using (customer);
select customer, cast(sum(balance * weight) filter (balance_date = '2026-01-31') as int) as january_share,
       cast(sum(balance * weight) filter (balance_date = '2026-02-28') as int) as february_share,
       cast(sum(balance) filter (balance_date = '2026-02-28') as int) as february_access from held group by 1 order by 1;
-- @name region_question
-- @expect [["2026-01-31", "West", 2500, 1500, 1500], ["2026-02-28", "East", 1200, 600, 1200], ["2026-02-28", "West", 1700, 1100, 1700]]
select cast(balance_date as text) as day, region, cast(sum(balance) as int) as joined, cast(sum(balance * weight) as int) as share, (select cast(sum(balance) as int) from balance b where b.balance_date = h.balance_date and exists (from held x where x.account = b.account and x.balance_date = b.balance_date and x.region = h.region)) as accounts_with_a_holder_here from held h group by h.balance_date, region order by 1, 2;
-- @name tests
-- @expect [["account and day where weights do not add up to 1", 0], ["account and day without a holder", 0]]
select 'account and day where weights do not add up to 1' as test, count(*) as bad from (select 1 from held group by balance_date, account having sum(weight) <> 1)
union all select 'account and day without a holder', count(*) from balance b where not exists (from held h where h.account = b.account and h.balance_date = b.balance_date);
