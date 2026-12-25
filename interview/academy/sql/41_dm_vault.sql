-- @name schema
create table feed(load_no int, source text, customer_id text, region text, credit_limit int);
insert into feed values (1,'crm','C1','West',null),(1,'crm','C2','North',null),(1,'billing','C1',null,500),(2,'crm','C1','East',null),(2,'crm','C2','North',null),(2,'billing','C1',null,900),(3,'crm','C1','West',null),(3,'billing','C3',null,100);
create table hub_customer as select md5(customer_id) as customer_hk, customer_id, min(load_no) as load_no, arg_min(source, load_no) as source from feed group by customer_id;
-- @name wrong_hash
-- @expect [["1 + 23", "202cb962", "af7eb0aa"], ["12 + 3", "202cb962", "e05f7a6f"]]
select a || ' + ' || b as key_parts, left(md5(a || b), 8) as without_separator, left(md5(a || '|' || b), 8) as with_separator from (values ('12', '3'), ('1', '23')) t(a, b) order by 1;
-- @name wrong_satellite
-- @expect [["C1", 1, "West"], ["C1", 2, "East"], ["C2", 1, "North"]]
create table sat_wrong as select customer_id, region, min(load_no) as load_no from feed where source = 'crm' group by customer_id, region;
select customer_id, load_no, region from sat_wrong order by 1, 2;
-- @name satellite
-- @expect [["C1", 1, "West"], ["C1", 2, "East"], ["C1", 3, "West"], ["C2", 1, "North"]]
create table sat_crm as
select md5(customer_id) as customer_hk, customer_id, load_no, region from feed where source = 'crm'
qualify region is distinct from lag(region) over (partition by customer_id order by load_no);
create table sat_billing as
select md5(customer_id) as customer_hk, customer_id, load_no, credit_limit from feed where source = 'billing'
qualify credit_limit is distinct from lag(credit_limit) over (partition by customer_id order by load_no);
select customer_id, load_no, region from sat_crm order by 1, 2;
-- @name wrong_join
-- @expect [["C1", 6], ["C2", 1], ["C3", 1]]
select h.customer_id, count(*) as rows from hub_customer h left join sat_crm c using (customer_hk) left join sat_billing b using (customer_hk) group by 1 order by 1;
-- @name point_in_time
-- @expect [["C1", 1, "West", 500], ["C1", 2, "East", 900], ["C1", 3, "West", 900], ["C2", 1, "North", null], ["C2", 2, "North", null], ["C2", 3, "North", null], ["C3", 3, null, 100]]
create table pit as select customer_hk, n as load_no, (select max(load_no) from sat_crm c where c.customer_hk = h.customer_hk and c.load_no <= n) as crm_load, (select max(load_no) from sat_billing b where b.customer_hk = h.customer_hk and b.load_no <= n) as billing_load
from hub_customer h, (values (1), (2), (3)) t(n) where h.load_no <= n;
select h.customer_id, p.load_no, c.region, b.credit_limit from pit p join hub_customer h using (customer_hk)
left join sat_crm c on c.customer_hk = p.customer_hk and c.load_no = p.crm_load left join sat_billing b on b.customer_hk = p.customer_hk and b.load_no = p.billing_load order by 1, 2;
