-- @name schema
create table cdc(id int, op text, lsn int, arrived int, val text);
insert into cdc values (1,'I',10,1,'a'),(1,'U',20,2,'b'),(1,'D',30,3,null),(1,'U',20,4,'b'),(2,'I',11,1,'x'),(2,'U',25,5,'z'),(2,'U',22,6,'y'),(3,'I',12,2,'k'),(3,'I',12,2,'k');
-- @name wrong_latest_arrival_resurrects_1
-- @expect [[1,"b"],[2,"y"],[3,"k"]]
with r as (select *, row_number() over(partition by id order by arrived desc) rn from cdc) select id, val from r where rn=1 and op<>'D' order by 1;
-- @name wrong_filter_deletes_first
-- @expect [[1,"b"],[2,"z"],[3,"k"]]
with r as (select *, row_number() over(partition by id order by lsn desc) rn from cdc where op<>'D') select id, val from r where rn=1 order by 1;
-- @name correct_source_order_then_drop_deletes
-- @expect [[2,"z"],[3,"k"]]
with r as (select *, row_number() over(partition by id order by lsn desc, case op when 'D' then 0 else 1 end, arrived desc) rn from cdc) select id, val from r where rn=1 and op<>'D' order by 1;
