---
id: NB-05
title: "Model a hotel: nights, cents and rooms"
kind: SQL
level: Senior to Staff
minutes: 55
covers: DM-02, DM-04, DM-10, DM-12
summary: Turn bookings into a fact with one row per night, split prices without losing a cent, and calculate occupancy fairly.
---
A hotel stores bookings. The questions are about nights. In this notebook you build the fact in between. Each answer is one query; think of it as the definition of a table.
```data
create table room(room int, opened date);
insert into room values (1,'2026-01-01'),(2,'2026-01-01');
create table booking(booking_id int, room int, arrival date, departure date, price_cents int, status text);
insert into booking values (1,1,'2026-03-01','2026-03-04',10000,'confirmed'),(2,2,'2026-03-03','2026-03-04',9000,'confirmed'),(3,2,'2026-03-01','2026-03-02',5000,'cancelled');
create table out_of_order(room int, day date);
create table booking_channel(booking_id int, channel text);
insert into booking_channel values (1,'web'),(1,'partner'),(2,'web');
```
## One row per night
Return `booking_id` and `night` (as text) for all **confirmed** bookings. A guest who arrives on 1 March and leaves on 4 March stays three nights.
```check
@the data as shown | | (1,'2026-03-01'),(1,'2026-03-02'),(1,'2026-03-03'),(2,'2026-03-03')
@a stay across the end of a month | insert into booking values (4,2,'2026-03-31','2026-04-02',8000,'confirmed'); | (1,'2026-03-01'),(1,'2026-03-02'),(1,'2026-03-03'),(2,'2026-03-03'),(4,'2026-03-31'),(4,'2026-04-01')
@arrival and departure on the same day are no night | insert into booking values (5,2,'2026-03-05','2026-03-05',3000,'confirmed'); | (1,'2026-03-01'),(1,'2026-03-02'),(1,'2026-03-03'),(2,'2026-03-03')
```
### Hint
The day of departure isn't a night. Compare `range` and `generate_series` in DuckDB: one of them excludes the end.
### Solution
```sql
select booking_id, strftime(night, '%Y-%m-%d') as night
from (select booking_id, unnest(range(arrival, departure, interval 1 day)) as night from booking where status = 'confirmed')
```
The grain in one sentence: *one row is one night of one confirmed booking*. Every later question becomes a simple `group by`.
### Trap
```sql
select booking_id, strftime(night, '%Y-%m-%d') as night
from (select booking_id, unnest(generate_series(arrival, departure, interval 1 day)) as night from booking where status = 'confirmed')
```
Including the departure day adds a night to each booking. On the day of departure the room would be taken by two bookings at once.
## Split the price without losing a cent
Divide each confirmed booking's price over its nights, in **whole cents**. The first nights get the remainder, one cent each. Return `booking_id`, `night` (as text) and `cents`.
```check
@the data as shown | | (1,'2026-03-01',3334),(1,'2026-03-02',3333),(1,'2026-03-03',3333),(2,'2026-03-03',9000)
@two cents are left over | update booking set price_cents = 10001 where booking_id = 1; | (1,'2026-03-01',3334),(1,'2026-03-02',3334),(1,'2026-03-03',3333),(2,'2026-03-03',9000)
```
### Hint
In whole numbers, 10000 = 3 × 3333 + 1. The remainder tells you how many nights get one cent more. DuckDB divides whole numbers with `//`.
### Solution
```sql
with night as (
  select booking_id, price_cents, unnest(range(arrival, departure, interval 1 day)) as night,
         date_diff('day', arrival, departure) as nights
  from booking where status = 'confirmed')
select booking_id, strftime(night, '%Y-%m-%d') as night,
       price_cents // nights + case when row_number() over (partition by booking_id order by night) <= price_cents % nights then 1 else 0 end as cents
from night
```
The parts always add up to the price. Which night gets the extra cent doesn't matter much. That it's a fixed rule does, because the result has to be the same each time.
### Trap
```sql
with night as (
  select booking_id, price_cents, unnest(range(arrival, departure, interval 1 day)) as night, date_diff('day', arrival, departure) as nights
  from booking where status = 'confirmed')
select booking_id, strftime(night, '%Y-%m-%d') as night, cast(round(price_cents / nights) as int) as cents from night
```
Three times 3333 is 9999. One cent is missing per booking, and finance will ask about the difference every month.
## Occupancy
For each night from 1 to 4 March 2026, return `night` (as text), `sold` and `available`. A room counts as available if it has opened and isn't out of order.
```check
@the data as shown | | ('2026-03-01',1,2),('2026-03-02',1,2),('2026-03-03',2,2),('2026-03-04',0,2)
@a room is out of order | insert into out_of_order values (2,'2026-03-02'); | ('2026-03-01',1,2),('2026-03-02',1,1),('2026-03-03',2,2),('2026-03-04',0,2)
@a third room opens | insert into room values (3,'2026-03-03'); | ('2026-03-01',1,2),('2026-03-02',1,2),('2026-03-03',2,3),('2026-03-04',0,3)
```
### Hint
Start from rooms times nights, not from bookings. A night on which nothing was sold still belongs in the result.
### Solution
```sql
with room_night as (
  select r.room, cast(d as date) as night
  from room r cross join generate_series(date '2026-03-01', date '2026-03-04', interval 1 day) t(d)
  where r.opened <= d and not exists (select 1 from out_of_order o where o.room = r.room and o.day = d))
select strftime(n.night, '%Y-%m-%d') as night, count(b.booking_id) as sold, count(*) as available
from room_night n
left join booking b on b.room = n.room and b.status = 'confirmed' and n.night >= b.arrival and n.night < b.departure
group by n.night
```
`sold` and `available` are both additive, so you can add them over any period and divide last. A stored percentage can't be added or averaged. This also relies on a rule: no room is sold twice for one night. Test that separately.
### Trap
```sql
with n as (select room, unnest(range(arrival, departure, interval 1 day)) as night from booking where status = 'confirmed')
select strftime(night, '%Y-%m-%d') as night, count(*) as sold, (select count(*) from room) as available from n group by night
```
Two errors: 4 March is missing because nobody slept there, and every room that exists today counts for all nights of the past.
## A booking with two channels
A booking can come through several channels. Return `channel` and `cents`: each confirmed booking's price, shared **equally** between its channels. The sum must equal the sum of all confirmed bookings. Bookings without a channel are `direct`. Whole numbers divide evenly in the checks.
```check
@the data as shown | | ('partner',5000),('web',14000)
@a booking without a channel | insert into booking values (6,1,'2026-03-10','2026-03-11',7000,'confirmed'); | ('direct',7000),('partner',5000),('web',14000)
@a cancelled booking has a channel | insert into booking_channel values (3,'web'); | ('partner',5000),('web',14000)
```
### Hint
Calculate the weight per booking first: 1 divided by the number of its channels.
### Solution
```sql
with bridge as (select booking_id, channel, count(*) over (partition by booking_id) as channels from booking_channel)
select coalesce(c.channel, 'direct') as channel, cast(sum(b.price_cents / coalesce(c.channels, 1)) as int) as cents
from booking b left join bridge c using (booking_id)
where b.status = 'confirmed' group by 1
```
That's a bridge table with a weight. The shares of one booking add up to 1, so the total stays right. If the price doesn't divide evenly, use the rule for cents from the second exercise.
### Trap
```sql
select coalesce(c.channel, 'direct') as channel, sum(b.price_cents) as cents
from booking b left join booking_channel c using (booking_id) where b.status = 'confirmed' group by 1
```
Booking 1 counts in full for both channels. As "revenue in which the channel took part" that's a legitimate number. As a split of revenue it isn't, since it adds up to more than was earned.
