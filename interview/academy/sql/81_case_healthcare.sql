-- @name schema
create table room_open(room text, opens int, closes int);  -- minutes since midnight
insert into room_open values ('R1',540,720),('R2',540,720);
create table visit(visit_id text, room text, starts int, ends int, status text, patient text);
insert into visit values ('V1','R1',540,570,'done','p1'),('V2','R1',560,600,'done','p2'),('V3','R1',600,630,'no show','p3'),('V4','R1',690,750,'done','p4'),
 ('V5','R2',540,600,'cancelled','p5'),('V6','R2',600,660,'done','p1'),('V7','R2',600,660,'done','p6');
create table diagnosis(patient text, area text, code text);
insert into diagnosis select 'a' || i, 'North', 'flu' from range(12) t(i) union all select 'b' || i, 'North', 'rare' from range(2) t(i) union all select 'c' || i, 'North', 'cold' from range(7) t(i)
union all select 'd' || i, 'South', 'flu' from range(9) t(i) union all select 'e' || i, 'South', 'cold' from range(6) t(i);
-- @name wrong_sum_of_minutes
-- @expect [["R1", 160, 88.9], ["R2", 180, 100.0]]
select room, sum(ends - starts) as "minutes booked", round(100.0 * sum(ends - starts) / 180, 1) as "utilisation %" from visit group by 1 order by 1;
-- @name busy_minutes
-- @expect [["R1", 90, 50.0], ["R2", 60, 33.3]]
create table busy as
with v as (select room, greatest(starts, opens) as s, least(ends, closes) as e from visit join room_open using (room) where status = 'done' and ends > opens and starts < closes),
g as (select *, case when s <= max(e) over (partition by room order by s, e rows between unbounded preceding and 1 preceding) then 0 else 1 end as new from v),
i as (select *, sum(new) over (partition by room order by s, e) as grp from g)
select room, min(s) as s, max(e) as e from i group by room, grp;
select room, sum(e - s) as "minutes used", round(100.0 * sum(e - s) / 180, 1) as "utilisation %" from busy group by 1 order by 1;
-- @name no_shows
-- @expect [[1, 6, 16.7]]
select count(*) filter (where status = 'no show') as "no shows", count(*) filter (where status in ('done', 'no show')) as expected, round(100.0 * count(*) filter (where status = 'no show') / count(*) filter (where status in ('done', 'no show')), 1) as "no-show %" from visit;
-- @name wrong_small_groups
-- @expect [["North", "cold", 7, 21], ["North", "flu", 12, 21], ["North", "rare", null, 21], ["South", "cold", 6, 15], ["South", "flu", 9, 15]]
select area, code, case when count(*) >= 5 then count(*) end as patients, sum(count(*)) over (partition by area) as "area total" from diagnosis group by 1, 2 order by 1, 2;
-- @name protected
-- @expect [["North", "cold", null, 21], ["North", "flu", 12, 21], ["North", "rare", null, 21], ["South", "cold", 6, 15], ["South", "flu", 9, 15]]
with n as (select area, code, count(*) as patients from diagnosis group by 1, 2),
r as (select *, count(*) filter (where patients < 5) over (partition by area) as small, row_number() over (partition by area order by patients) as rn from n)
select area, code, case when patients >= 5 and not (small = 1 and rn = 2) then patients end as patients, sum(patients) over (partition by area) as "area total" from r order by 1, 2;
