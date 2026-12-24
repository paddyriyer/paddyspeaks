-- @name schema
create table play(session_id text, profile_id text, device text, s timestamp, e timestamp);
insert into play values
 ('S1','P1','tv','2026-03-01 20:00','2026-03-01 21:00'),('S2','P1','phone','2026-03-01 20:30','2026-03-01 21:30'),
 ('S3','P1','tablet','2026-03-01 20:45','2026-03-01 20:50'),('S4','P1','phone','2026-03-01 21:20','2026-03-01 21:40'),
 ('S5','P1','tv','2026-03-01 22:00','2026-03-01 22:30'),('S6','P2','tv','2026-03-01 23:50','2026-03-02 00:20');
-- @name stream_minutes
-- @expect [["P1", 175], ["P2", 30]]
select profile_id as profile, cast(sum(date_diff('minute', s, e)) as int) as "stream minutes" from play group by 1 order by 1;
-- @name wrong_lag_islands
-- @expect [["P1", 140], ["P2", 30]]
with f as (select *, case when s <= lag(e) over (partition by profile_id order by s) then 0 else 1 end is_new from play),
g as (select *, sum(is_new) over (partition by profile_id order by s) grp from f),
i as (select profile_id, grp, min(s) s, max(e) e from g group by 1, 2)
select profile_id as profile, cast(sum(date_diff('minute', s, e)) as int) as "viewing minutes" from i group by 1 order by 1;
-- @name running_end
-- @expect [["S1", "20:00", "21:00", null, null], ["S2", "20:30", "21:30", "21:00", "21:00"], ["S3", "20:45", "20:50", "21:30", "21:30"], ["S4", "21:20", "21:40", "20:50", "21:30"], ["S5", "22:00", "22:30", "21:40", "21:40"]]
select session_id as session, strftime(s, '%H:%M') as "start", strftime(e, '%H:%M') as "end",
       strftime(lag(e) over w, '%H:%M') as "lag(end)",
       strftime(max(e) over (w rows between unbounded preceding and 1 preceding), '%H:%M') as "running max(end)"
from play where profile_id = 'P1' window w as (partition by profile_id order by s) order by s;
-- @name viewing_minutes
-- @expect [["P1", 130], ["P2", 30]]
with f as (
  select *, case when s <= max(e) over (partition by profile_id order by s, e, session_id
                    rows between unbounded preceding and 1 preceding) then 0 else 1 end is_new from play),
g as (select *, sum(is_new) over (partition by profile_id order by s, e, session_id) grp from f),
i as (select profile_id, grp, min(s) s, max(e) e from g group by 1, 2)
select profile_id as profile, cast(sum(date_diff('minute', s, e)) as int) as "viewing minutes" from i group by 1 order by 1;
-- @name split_at_midnight
-- @expect [["2026-03-01", 10], ["2026-03-02", 20]]
select cast(d.d as date) as "day", cast(sum(date_diff('minute', greatest(s, d.d), least(e, d.d + interval 1 day))) as int) as minutes
from play join (values (timestamp '2026-03-01 00:00'), (timestamp '2026-03-02 00:00')) d(d) on s < d.d + interval 1 day and e > d.d
where profile_id = 'P2' group by 1 order by 1;
-- @name peak_concurrency
-- @expect [["P1", 3], ["P2", 1]]
with ev as (select profile_id, s ts, 1 delta from play union all select profile_id, e, -1 from play),
r as (select profile_id, sum(delta) over (partition by profile_id order by ts, delta rows unbounded preceding) live from ev)
select profile_id as profile, cast(max(live) as int) as "peak streams" from r group by 1 order by 1;
