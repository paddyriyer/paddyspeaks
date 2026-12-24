-- @name schema
create table inv(product text, warehouse text, snapshot_date date, on_hand int);
insert into inv values ('P1','W1','2026-03-29',10),('P1','W1','2026-03-30',12),('P1','W1','2026-03-31',8),('P2','W1','2026-03-29',5),('P2','W1','2026-03-30',5),('P1','W2','2026-03-31',4);
-- @name wrong_sum_over_time
-- @expect [["P1",34],["P2",10]]
select product, cast(sum(on_hand) as int) from inv group by 1 order by 1;
-- @name wrong_global_last_date_drops_P2
-- @expect [["P1",12]]
select product, cast(sum(on_hand) as int) from inv where snapshot_date=(select max(snapshot_date) from inv) group by 1 order by 1;
-- @name correct_last_known_per_series
-- @expect [["P1",12,0],["P2",5,1]]
with r as (select *, row_number() over(partition by product, warehouse order by snapshot_date desc) rn from inv where snapshot_date<=date '2026-03-31')
select product, cast(sum(on_hand) as int), max(date '2026-03-31'-snapshot_date) stale_days from r where rn=1 group by 1 order by 1;
