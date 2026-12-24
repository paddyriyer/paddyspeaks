-- @name schema
create table txn(txn_id text, card_id text, ts timestamp, amount decimal(12,2));
insert into txn values ('T1','K1','2026-03-01 10:00',20),('T2','K1','2026-03-01 10:05',30),('T3','K1','2026-03-01 10:05',40),
 ('T4','K1','2026-03-01 23:00',500),('T5','K1','2026-03-03 09:00',15),('T6','K2','2026-03-01 12:00',60);
create table fraud_label(txn_id text, known_at timestamp);
insert into fraud_label values ('T2','2026-03-20 00:00'),('T4','2026-03-25 00:00');
-- @name wrong_daily_aggregate
-- @expect [["T1", 4, 590.0], ["T2", 4, 590.0], ["T3", 4, 590.0], ["T4", 4, 590.0], ["T5", 1, 15.0], ["T6", 1, 60.0]]
select t.txn_id as txn, d.n as "count feature", d.s as "amount feature"
from txn t join (select card_id, cast(ts as date) d, count(*) n, sum(amount) s from txn group by 1, 2) d
  on d.card_id = t.card_id and d.d = cast(t.ts as date) order by 1;
-- @name point_in_time
-- @expect [["T1", 0, 0.0], ["T2", 1, 20.0], ["T3", 1, 20.0], ["T4", 3, 90.0], ["T5", 0, 0.0], ["T6", 0, 0.0]]
select t.txn_id as txn, count(p.txn_id) as "count, prior 24 h", coalesce(sum(p.amount), 0) as "amount, prior 24 h"
from txn t left join txn p
  on p.card_id = t.card_id and p.ts < t.ts and p.ts >= t.ts - interval 24 hour
group by 1 order by 1;
-- @name point_in_time_window
-- @expect [["T1", 0, 0.0], ["T2", 1, 20.0], ["T3", 1, 20.0], ["T4", 3, 90.0], ["T5", 0, 0.0], ["T6", 0, 0.0]]
select txn_id as txn, count(*) over w as "count, prior 24 h", coalesce(sum(amount) over w, 0) as "amount, prior 24 h"
from txn window w as (partition by card_id order by ts
  range between interval 24 hour preceding and interval 1 microsecond preceding) order by 1;
-- @name wrong_missing_label_is_negative
-- @expect [[6, 1, 16.7]]
select count(*) as rows, count(l.txn_id) as fraud, round(100.0 * count(l.txn_id) / count(*), 1) as "fraud rate %"
from txn t left join fraud_label l on l.txn_id = t.txn_id and l.known_at <= timestamp '2026-03-22 00:00';
-- @name label_status
-- @expect [["2026-03-22", "fraud", 1], ["2026-03-22", "not yet known", 5], ["2026-04-05", "fraud", 2], ["2026-04-05", "legitimate", 4]]
with cut(as_of) as (values (timestamp '2026-03-22 00:00'), (timestamp '2026-04-05 00:00'))
select cast(as_of as date) as "training cut", case when l.txn_id is not null then 'fraud'
     when t.ts <= as_of - interval 30 day then 'legitimate' else 'not yet known' end as label, count(*) as rows
from cut cross join txn t left join fraud_label l on l.txn_id = t.txn_id and l.known_at <= as_of
group by 1, 2 order by 1, 2;
