-- @name schema
create table touch(touch_id text, user_id text, channel text, kind text, ts timestamp);
insert into touch values
 ('T1','U1','search','click','2026-03-01 10:00'),('T2','U1','social','click','2026-03-03 09:00'),('T3','U1','display','view','2026-03-03 20:00'),
 ('T4','U2','display','view','2026-03-05 12:00'),('T5','U3','search','click','2026-03-01 08:00');
create table conversion(conversion_id text, user_id text, ts timestamp, value decimal(12,2));
insert into conversion values ('V1','U1','2026-03-04 08:00',100),('V2','U2','2026-03-05 22:00',60),('V3','U3','2026-03-08 08:00',40),('V4','U4','2026-03-06 09:00',50),('V5','U1','2026-03-20 08:00',30);
-- @name wrong_join_every_touch
-- @expect [["display", 160.0], ["search", 140.0], ["social", 100.0]]
select t.channel, sum(c.value) as revenue
from conversion c join touch t
  on t.user_id = c.user_id and t.ts <= c.ts and t.ts >= c.ts - interval 7 day
group by 1 order by 1;
-- @name candidate_rows
-- @expect [["V1", 3], ["V2", 1], ["V3", 1], ["V4", 0], ["V5", 0]]
select c.conversion_id as conversion, count(t.touch_id) as "touches in window"
from conversion c left join touch t on t.user_id = c.user_id and t.ts <= c.ts and t.ts >= c.ts - interval 7 day
group by 1 order by 1;
-- @name last_touch
-- @expect [["V1", "social", 100.0], ["V2", "display", 60.0], ["V3", "search", 40.0], ["V4", "unattributed", 50.0], ["V5", "unattributed", 30.0]]
with ranked as (
  select c.conversion_id, c.value, t.channel,
         row_number() over (partition by c.conversion_id
           order by (t.kind = 'click') desc nulls last, t.ts desc nulls last, t.touch_id desc) rn
  from conversion c left join touch t
    on t.user_id = c.user_id and t.ts <= c.ts
   and t.ts >= c.ts - case t.kind when 'click' then interval 7 day else interval 1 day end)
select conversion_id as conversion, coalesce(channel, 'unattributed') as channel, value from ranked where rn = 1 order by 1;
-- @name by_channel
-- @expect [["display", 60.0], ["search", 40.0], ["social", 100.0], ["unattributed", 80.0]]
with ranked as (
  select c.conversion_id, c.value, t.channel,
         row_number() over (partition by c.conversion_id order by (t.kind = 'click') desc nulls last, t.ts desc nulls last, t.touch_id desc) rn
  from conversion c left join touch t on t.user_id = c.user_id and t.ts <= c.ts
   and t.ts >= c.ts - case t.kind when 'click' then interval 7 day else interval 1 day end)
select coalesce(channel, 'unattributed') as channel, sum(value) as revenue from ranked where rn = 1 group by 1 order by 1;
-- @name total_conversion_value
-- @expect [[280.0]]
select sum(value) as "total conversion value" from conversion;
