-- @name schema
create table claim(claim_id text, accident_on date, reported_on date);
insert into claim values ('C1','2024-03-10','2024-03-20'),('C2','2024-11-05','2025-02-01'),('C3','2025-06-01','2025-06-02'),('C4','2025-12-20','2026-01-15');
create table claim_event(claim_id text, seq int, posted_on date, kind text, amount decimal(12,2));  -- 'reserve' sets the open reserve, 'payment' adds
insert into claim_event values ('C1',1,'2024-03-20','reserve',1000),('C1',2,'2024-06-01','payment',400),('C1',3,'2024-06-01','reserve',600),('C1',4,'2025-04-01','payment',700),('C1',5,'2025-04-01','reserve',0),
 ('C2',1,'2025-02-01','reserve',5000),('C2',2,'2025-09-01','reserve',8000),('C2',3,'2026-02-01','payment',3000),('C2',4,'2026-02-01','reserve',4500),
 ('C3',1,'2025-06-02','reserve',2000),('C3',2,'2025-08-01','payment',1500),('C3',3,'2025-08-01','reserve',0),('C4',1,'2026-01-15','reserve',900);
-- @name wrong_sum_reserves
-- @expect [[2024, 1100.0, 14600.0], [2025, 1500.0, 2000.0]]
select year(accident_on) as "accident year", sum(amount) filter (where kind = 'payment') as paid, sum(amount) filter (where kind = 'reserve') as reserve
from claim join claim_event using (claim_id) where posted_on <= date '2025-12-31' group by 1 order by 1;
-- @name at_valuation
-- @expect [["2024-12-31", "C1", 400.0, 600.0, 1000.0], ["2025-12-31", "C1", 1100.0, 0.0, 1100.0], ["2025-12-31", "C2", 0.0, 8000.0, 8000.0], ["2025-12-31", "C3", 1500.0, 0.0, 1500.0], ["2026-03-31", "C1", 1100.0, 0.0, 1100.0], ["2026-03-31", "C2", 3000.0, 4500.0, 7500.0], ["2026-03-31", "C3", 1500.0, 0.0, 1500.0], ["2026-03-31", "C4", 0.0, 900.0, 900.0]]
create table valuation as
with v(as_of) as (values (date '2024-12-31'), (date '2025-12-31'), (date '2026-03-31'))
select as_of, claim_id, year(accident_on) as accident_year,
       coalesce(sum(amount) filter (where kind = 'payment'), 0) as paid,
       coalesce(max_by(amount, seq) filter (where kind = 'reserve'), 0) as reserve
from v join claim on reported_on <= as_of join claim_event using (claim_id) where posted_on <= as_of group by all;
select strftime(as_of, '%Y-%m-%d') as "as of", claim_id as claim, paid, reserve, paid + reserve as incurred from valuation order by 1, 2;
-- @name triangle
-- @expect [[2024, 1000.0, 9100.0], [2025, 1500.0, null]]
select accident_year as "accident year", sum(paid + reserve) filter (where year(as_of) = accident_year) as "after year 1",
       sum(paid + reserve) filter (where year(as_of) = accident_year + 1 and month(as_of) = 12) as "after year 2"
from valuation group by 1 order by 1;
-- @name wrong_closed_only
-- @expect [["closed claims only", 2, 1300.0], ["all claims, paid + reserve", 4, 2750.0]]
select 'closed claims only' as measured, count(*) as claims, round(avg(paid)) as "average cost" from valuation where as_of = '2026-03-31' and reserve = 0
union all select 'all claims, paid + reserve', count(*), round(avg(paid + reserve)) from valuation where as_of = '2026-03-31';
