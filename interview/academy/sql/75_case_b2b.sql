-- @name schema
create table opp_history(opp text, changed_on date, stage text, amount int, close_on date);
insert into opp_history values ('O1','2026-01-10','open',100,'2026-03-15'),('O1','2026-04-02','open',150,'2026-05-15'),('O2','2026-02-01','open',200,'2026-03-20'),('O2','2026-03-18','won',180,'2026-03-18'),
 ('O3','2026-02-10','open',90,'2026-03-30'),('O3','2026-04-10','lost',90,'2026-04-10'),('O4','2026-03-05','open',300,'2026-06-10'),('O4','2026-04-20','open',240,'2026-06-20'),
 ('O5','2026-04-15','open',70,'2026-06-01'),('O6','2026-01-20','open',60,'2026-02-10'),('O6','2026-05-10','won',60,'2026-05-10'),('O7','2026-04-05','open',40,'2026-06-10'),('O7','2026-05-20','lost',40,'2026-05-20');
create table version as select *, coalesce(lead(changed_on) over (partition by opp order by changed_on), date '9999-12-31') as valid_to from opp_history;
-- @name wrong_from_current
-- @expect [[2, 390]]
select count(*) as open, sum(amount) as pipeline from (select opp, arg_max(stage, changed_on) stage, arg_max(amount, changed_on) amount, min(changed_on) created from opp_history group by 1)
where created <= date '2026-03-31' and stage = 'open';
-- @name as_of
-- @expect [["2026-03-31", 4, 550], ["2026-06-30", 3, 460]]
create table snap as select d as as_of, v.* from (values (date '2026-03-31'), (date '2026-06-30')) t(d) join version v on v.changed_on <= d and v.valid_to > d;
select strftime(as_of, '%Y-%m-%d') as "as of", count(*) as open, sum(amount) as pipeline from snap where stage = 'open' group by 1 order by 1;
-- @name movements
-- @expect [["decreased", 1, -60], ["increased", 1, 50], ["lost", 1, -90], ["new", 1, 70], ["won", 1, -60]]
create table bridge as
select coalesce(a.opp, b.opp) as opp, coalesce(a.amount, 0) as at_start, case when b.stage = 'open' then b.amount else 0 end as at_end,
       case when a.opp is null and b.stage = 'open' then 'new' when b.stage in ('won', 'lost') then b.stage when b.amount > a.amount then 'increased' when b.amount < a.amount then 'decreased' else 'unchanged' end as movement
from (select * from snap where as_of = '2026-03-31' and stage = 'open') a full join (select * from snap where as_of = '2026-06-30') b using (opp) where a.opp is not null or b.stage = 'open';
select movement, count(*) as opportunities, sum(at_end - at_start) as amount from bridge group by 1 order by 1;
-- @name bridge_check
-- @expect [[550, -90, 460]]
select sum(at_start) as "31 March", sum(at_end - at_start) as movements, sum(at_end) as "30 June" from bridge;
-- @name created_and_closed
-- @expect [["O7", "lost", "2026-05-20"]]
select opp, stage as result, strftime(changed_on, '%Y-%m-%d') as closed from opp_history h where stage in ('won', 'lost') and changed_on between date '2026-04-01' and date '2026-06-30'
  and not exists (select 1 from snap s where s.opp = h.opp and s.as_of = '2026-03-31' and s.stage = 'open') order by 1;
-- @name win_rate
-- @expect [["closed in the period", 2, 4], ["all created", 2, 7]]
select 'closed in the period' as basis, count(*) filter (where stage = 'won') as won, count(*) as of_deals from opp_history where stage in ('won', 'lost') and changed_on <= '2026-06-30'
union all select 'all created', count(*) filter (where stage = 'won'), count(distinct opp) from opp_history;
