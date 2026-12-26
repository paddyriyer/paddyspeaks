-- @name schema
create table booking(booking_id text, booked_on date, cancelled_on date, price int);  -- price in cents, for the whole booking
insert into booking values ('B1','2026-01-10',null,30000),('B2','2026-02-01','2026-04-20',20000),('B3','2026-03-15',null,10000),('B4','2026-04-25',null,25000);
create table leg(booking_id text, leg_no int, flight text, departs date, km int);
insert into leg values ('B1',1,'F1','2026-05-01',800),('B1',2,'F2','2026-05-01',400),('B1',3,'F9','2026-05-10',1200),('B2',1,'F1','2026-05-01',800),('B3',1,'F1','2026-05-01',800),('B3',2,'F9','2026-05-10',1200),('B3',3,'F3','2026-05-11',1000),('B4',1,'F1','2026-05-01',800);
-- @name wrong_price_per_leg
-- @expect [[1450.0, 650.0]]
select sum(price) / 100.0 as "revenue, joined to legs", (select sum(price) / 100.0 from booking where cancelled_on is null) as "revenue, bookings" from booking join leg using (booking_id) where cancelled_on is null;
-- @name allocate
-- @expect [["B1", 1, "F1", 100.0], ["B1", 2, "F2", 50.0], ["B1", 3, "F9", 150.0], ["B3", 1, "F1", 26.67], ["B3", 2, "F9", 40.0], ["B3", 3, "F3", 33.33]]
create table leg_revenue as
with share as (select l.*, price, price * km // sum(km) over w as cents, (price * km) % sum(km) over w as rest from leg l join booking using (booking_id) window w as (partition by booking_id))
select booking_id, leg_no, flight, departs, cents + case when row_number() over (partition by booking_id order by rest desc, leg_no) <= price - sum(cents) over (partition by booking_id) then 1 else 0 end as cents from share;
select booking_id as booking, leg_no as leg, flight, cents / 100.0 as revenue from leg_revenue where booking_id in ('B1', 'B3') order by 1, 2;
-- @name wrong_on_the_books
-- @expect [[60, 1], [30, 2], [10, 2], [0, 3]]
select days as "days before", count(*) as booked from (values (60), (30), (10), (0)) t(days) join leg on flight = 'F1' join booking using (booking_id)
where cancelled_on is null and booked_on <= departs - days group by 1 order by 1 desc;
-- @name on_the_books
-- @expect [[60, 2], [30, 3], [10, 2], [0, 3]]
select days as "days before", count(*) as booked from (values (60), (30), (10), (0)) t(days) join leg on flight = 'F1' join booking using (booking_id)
where booked_on <= departs - days and (cancelled_on is null or cancelled_on > departs - days) group by 1 order by 1 desc;
