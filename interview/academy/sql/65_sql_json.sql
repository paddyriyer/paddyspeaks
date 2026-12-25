-- @name schema
create table event(id int, doc json);
insert into event values (1,'{"user":{"id":9007199254740993},"items":[{"sku":"A","qty":2,"price":10},{"sku":"B","qty":1,"price":5}],"coupons":["X","Y"]}'),
(2,'{"user":{"id":7},"items":[{"sku":"A","qty":1,"price":10}],"coupons":[]}'),(3,'{"user":{"id":8},"items":[],"coupons":null}'),(4,'{"user":{"id":null},"items":[{"sku":"C","qty":"3","price":4}]}');
-- @name wrong_two_unnests
-- @expect [[1, 50]]
select id, sum((i->>'qty')::int * (i->>'price')::int) as revenue from event, unnest(cast(doc->'items' as json[])) t(i), unnest(cast(doc->'coupons' as json[])) c(k) group by id order by id;
-- @name revenue
-- @expect [[1, 25, 2], [2, 10, 1], [3, 0, 0], [4, 12, 1]]
select e.id, coalesce(sum((i->>'qty')::int * (i->>'price')::int), 0) as revenue, count(i) as items
from event e left join lateral (select unnest(cast(doc->'items' as json[])) as i) on true group by e.id order by e.id;
-- @name coupons
-- @expect [[1, "has values", 2], [2, "empty list", 0], [3, "null", 0], [4, "field is missing", 0]]
select id, case when not json_exists(doc, '$.coupons') then 'field is missing' when json_type(doc->'coupons') = 'NULL' then 'null' when json_array_length(doc->'coupons') = 0 then 'empty list' else 'has values' end as coupons,
       coalesce(json_array_length(doc->'coupons'), 0)::int as n from event order by id;
-- @name big_ids
-- @expect [["9007199254740993", "9007199254740992"]]
select doc->'user'->>'id' as as_text, cast(cast(cast(doc->'user'->>'id' as double) as hugeint) as text) as through_a_float from event where id = 1;
-- @name null_or_text
-- @expect [["null", null, true]]
select cast(doc->'user'->'id' as text) as arrow_one, doc->'user'->>'id' as arrow_two, (doc->'user'->>'id') is null as is_null from event where id = 4;
