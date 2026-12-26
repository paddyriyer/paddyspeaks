-- @name schema
create table question(q text, expected text, answered boolean, grounded boolean); insert into question values ('Q1','D1',true,true),('Q2','D4',true,false),('Q3','D7',false,null),('Q4','D9',true,true),('Q5',null,true,false),('Q6',null,false,null);  -- expected is empty if no document has the answer
create table hit(q text, rank int, doc text); insert into hit values ('Q1',1,'D1'),('Q1',2,'D2'),('Q1',3,'D3'),('Q2',1,'D5'),('Q2',2,'D6'),('Q2',3,'D8'),('Q3',1,'D2'),('Q3',2,'D7'),('Q3',3,'D1'),('Q4',1,'D3'),('Q4',2,'D5'),('Q4',3,'D9'),('Q5',1,'D2'),('Q5',2,'D3'),('Q5',3,'D5'),('Q6',1,'D8'),('Q6',2,'D6'),('Q6',3,'D2');
create table step(q text, part text, ms int); insert into step values ('Q1','search',40),('Q1','rerank',60),('Q1','model',900),('Q2','search',45),('Q2','rerank',70),('Q2','model',1100),('Q3','search',900),('Q3','rerank',65),('Q3','model',800),('Q4','search',50),('Q4','rerank',80),('Q4','model',3000),('Q5','search',42),('Q5','rerank',700),('Q5','model',1000),('Q6','search',48),('Q6','rerank',75),('Q6','model',950);
-- @name wrong_one_score
-- @expect [[50.0, 66.7]]
select round(100.0 * count(*) filter (where grounded) / count(*) filter (where answered), 1) as "correct of the answered %", round(100.0 * count(*) filter (where answered) / count(*), 1) as "answered %" from question;
-- @name retrieval
-- @expect [[1, 4, 1, 25.0], [2, 4, 2, 50.0], [3, 4, 3, 75.0]]
create table found as select question.q, expected, answered, grounded, min(rank) as rank from question left join hit on hit.q = question.q and doc = expected group by all;
select k, count(*) as questions, count(*) filter (where rank <= k) as found, round(100.0 * count(*) filter (where rank <= k) / count(*), 1) as "recall %" from found cross join (values (1), (2), (3)) t(k) where expected is not null group by 1 order by 1;
-- @name mrr
-- @expect [[0.458]]
select round(avg(coalesce(1.0 / rank, 0)), 3) as "mean reciprocal rank" from found where expected is not null;
-- @name where_it_fails
-- @expect [["correct", 2, "Q1 Q4"], ["invented: no document has it", 1, "Q5"], ["refused, though found", 1, "Q3"], ["rightly refused", 1, "Q6"], ["search: document not found", 1, "Q2"]]
select case when expected is null and answered then 'invented: no document has it' when expected is null then 'rightly refused' when rank is null then 'search: document not found' when not answered then 'refused, though found' when not grounded then 'model: ignored the document' else 'correct' end as outcome,
       count(*) as questions, string_agg(q, ' ' order by q) as which from found group by 1 order by 1;
-- @name wrong_latency
-- @expect [[4600]]
select sum(p) as "sum of the slowest parts" from (select part, max(ms) as p from step group by 1);
-- @name latency
-- @expect [[3130, 1479.0]]
select max(total) as "slowest question", round(median(total)) as median from (select q, sum(ms) as total from step group by 1);
