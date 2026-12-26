-- @name schema
create table player(player text, installed_on date);
insert into player values ('G1','2026-03-01'),('G2','2026-03-01'),('G3','2026-03-01'),('G4','2026-03-01'),('G5','2026-03-02'),('G6','2026-03-02'),('G7','2026-03-07'),('G8','2026-03-07');
create table play(player text, ts timestamp, cents int);  -- one row per action, cents > 0 is a purchase
insert into play values ('G1','2026-03-01 10:00',0),('G1','2026-03-01 10:20',0),('G1','2026-03-01 11:30',199),('G1','2026-03-02 09:00',0),('G1','2026-03-08 09:00',0),('G2','2026-03-01 12:00',0),('G2','2026-03-02 12:00',999),
 ('G3','2026-03-01 13:00',0),('G3','2026-03-08 20:00',0),('G4','2026-03-01 23:50',0),('G4','2026-03-02 00:10',0),('G5','2026-03-02 08:00',0),('G5','2026-03-03 08:00',0),('G6','2026-03-02 09:00',0),('G7','2026-03-07 10:00',0),('G7','2026-03-08 10:00',0),('G8','2026-03-07 11:00',0);
-- @name sessions
-- @expect [["G1", 4, 5.0], ["G4", 1, 20.0]]
create table session as
with s as (select *, case when ts - lag(ts) over (partition by player order by ts) <= interval 30 minute then 0 else 1 end as new from play), n as (select *, sum(new) over (partition by player order by ts) as no from s)
select player, no, min(ts) as starts, max(ts) as ends, count(*) as actions, sum(cents) as cents from n group by 1, 2;
select player, count(*) as sessions, round(avg(date_diff('minute', starts, ends)), 1) as minutes from session where player in ('G1', 'G4') group by 1 order by 1;
-- @name wrong_retention
-- @expect [[8, 2, 25.0]]
select count(distinct p.player) as players, count(distinct y.player) filter (where cast(ts as date) = installed_on + 7) as "back on day 7", round(100.0 * count(distinct y.player) filter (where cast(ts as date) = installed_on + 7) / count(distinct p.player), 1) as "day 7 %" from player p left join play y using (player);
-- @name retention
-- @expect [["01 Mar", 1, 4, 3, 75.0], ["01 Mar", 7, 4, 2, 50.0], ["02 Mar", 1, 2, 1, 50.0], ["07 Mar", 1, 2, 1, 50.0]]
create table cohort as
select installed_on, day_n, count(distinct p.player) as players, count(distinct y.player) as back from player p cross join (values (1), (7)) d(day_n) left join play y on y.player = p.player and cast(y.ts as date) = installed_on + day_n
where installed_on + day_n <= date '2026-03-08' group by 1, 2;
select strftime(installed_on, '%d %b') as installed, day_n as day, players, back, round(100.0 * back / players, 1) as "%" from cohort order by installed_on, day_n;
-- @name retention_total
-- @expect [[1, 8, 5, 62.5], [7, 4, 2, 50.0]]
select day_n as day, sum(players) as players, sum(back) as back, round(100.0 * sum(back) / sum(players), 1) as "%" from cohort group by 1 order by 1;
-- @name money
-- @expect [[11.98, 2, 8, 1.5, 0.8, 5.99]]
select round(sum(cents) / 100.0, 2) as revenue, count(distinct player) filter (where cents > 0) as buyers, count(distinct player) as players, round(sum(cents) / 100.0 / count(distinct player), 2) as "per player",
       round(sum(cents) / 100.0 / count(distinct (player, cast(ts as date))), 2) as "per player and active day", round(sum(cents) / 100.0 / count(distinct player) filter (where cents > 0), 2) as "per buyer" from play;
