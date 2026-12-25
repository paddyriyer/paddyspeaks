---
id: DE-10
title: Inside a Parquet file: sorting, types and row groups
area: Distributed data engineering
minutes: 45
visual: de10
labs: python/bench_parquet.py
evidence: EXECUTED with PyArrow on one core, synthetic data; Spark behaviour from documentation
summary: Sorting by customer made one column forty times smaller and the file bigger. What Parquet really stores, and what it's worth.
---
## Candidate
A table of {{cell:DE-10:run:0:0}} events: `event_time`, `customer_id`, `country`, `amount`, and `event_id` (a random number). It's stored as Parquet with zstd, in the order of time.

Someone proposes four changes:
1. Sort by `customer_id`, "because sorted data compresses better"
2. Store the timestamp as a real timestamp and not as text
3. Use very small row groups, "so that we can skip more"
4. Use Arrow files instead, "because Arrow is faster"

What does each do to the size and to the reading? Which would you accept?

## Learn
### The parts of a file
```text
file
└─ row group           for example 1,000,000 rows
   └─ column chunk     all values of one column in that group
      └─ page          about 1 MB: the unit of encoding and compression
footer                 schema, positions, smallest and largest value per chunk
```

A reader starts with the **footer**. From it, it knows which columns and row groups it needs, and reads only those.

### Two steps make it small
1. **Encoding** uses what the values have in common. *Dictionary:* `Austria` is stored once, and then only its number. *Run length:* "Austria, 5,000 times". *Delta:* differences between neighbours.
2. **Compression** (zstd, Snappy) then works on the encoded bytes.

One column chunk from our file:

{{table:DE-10:chunk}}

### Three formats, three purposes
| Format | For |
|---|---|
| Parquet | storage, read by almost every engine |
| ORC | the same idea, mostly in the Hive world |
| Arrow | the layout **in memory**, for handing data between programs without converting it |

**Vectorized** execution means: the engine works on a batch of column values at once, not row by row. Columnar files and Arrow make that possible.

## Trap
"Sorted data compresses better, so sort by customer."

{{table:DE-10:columns}}

`customer_id` went from {{cell:DE-10:columns:1:1}} MB to {{cell:DE-10:columns:1:2}} MB. But the **file got bigger**. The rows had been in order of time, and that order was lost, so `event_time` more than doubled. Two columns don't care: random numbers don't compress in any order.

You can sort by one thing. Ask which column gains, and which one pays.

## Solution
**1. Sort by customer? Yes, if you *look for* customers.** The reason is skipping, not size:

{{table:DE-10:groups}}

In time order, every group may contain customer 4242. In customer order, only one.

**2. Real types? Yes, but not mainly for size:**

{{table:DE-10:types}}

The timestamp as text needs twice the space. The numbers hardly differ, since the dictionary and zstd remove most of the waste. The real reasons are correct comparisons, useful statistics, and no parsing in each query.

**3. Small row groups? No.** Going from groups of 1,000,000 to 100,000 rows costs about 30% in size here, because each group has its own dictionaries. And with groups of 1,000, the footer has to describe {{cell:DE-10:groups:3:2}} groups. The usual size is 128 MB or more per group; let pages do the fine skipping.

**4. Arrow files for storage? No.**

{{table:DE-10:formats}}

Uncompressed Arrow is the fastest to read, since nothing has to be unpacked, and nearly three times as large as Parquet. That's right for a cache or for a handover between two programs. For a data lake, Parquet is the better choice: small, and one column is read in milliseconds.

CSV is slowest, as it must read everything to get one column.

### 60–90 second answer
"Parquet stores columns in row groups, encodes them with dictionaries and run lengths, and then compresses. The footer has the smallest and largest value per column and group, so readers skip. Sorting by customer makes that column tiny, but it destroys the time order, and in our test the file got bigger overall. I'd still sort by customer if queries look for customers, because then one group is read and not all. I'd use real types, mainly for correct comparisons and usable statistics. Tiny row groups cost space and make the footer huge. And Arrow is a memory format: great between programs, too large for a lake."

## Followups
1. Q: Why is the dictionary sometimes given up?
   A: If a column has too many different values, the dictionary gets larger than its limit, and the writer goes on with plain values. For a random id, that's right. If it happens to a column you filter on, sorting or larger pages may help.
2. Q: Snappy, zstd or gzip?
   A: zstd is a good default today: clearly smaller than Snappy, and still fast to read. Snappy is a little cheaper in CPU. Gzip is only needed for old readers. The difference matters less than the layout, so I'd measure it once with my own data.
3. Q: How do you read a deeply nested JSON column efficiently?
   A: As a struct with typed fields, Parquet stores each inner field as its own column, so you can read only one. As a text column, everything is read and parsed. New formats have a *variant* type that stores common fields separately. Check that all your engines support it.
4. Q: A column is added to the table. What about the old files?
   A: They stay. The reader fills in NULL for the missing column. Trouble comes from renaming and from changed types. Iceberg and Delta (with column mapping) identify columns by id and not by name, which makes renaming safe.
5. Q: Can statistics be wrong or missing?
   A: Missing, yes: some writers leave them out or cut long texts. There have also been bugs, and careful readers ignore statistics from certain old writers. If nothing is skipped although the data is sorted, look into the footer with `pq.read_metadata`.
6. Q: Why not one single huge file per day?
   A: Reading in parallel works, because row groups can be read separately. But writing needs one task with a lot of memory, and replacing one row means rewriting it all in copy-on-write tables. 128 MB to 1 GB per file is the usual range.

## Cards
- Q: [Definition] What are the levels inside a Parquet file? | A: Row group, column chunk, page. The footer describes them.
- Q: [Mechanism] What does a reader look at first? | A: The footer: schema, positions, and the smallest and largest value per column chunk.
- Q: [Definition] What is dictionary encoding? | A: Each distinct value is stored once, and rows hold only its number.
- Q: [Trap] You sort by customer and the file grows. How? | A: Another column, such as the time, lost its order and compresses worse.
- Q: [Decision] Main reason to sort a file by customer? | A: Skipping: only a few row groups can hold the customer you look for.
- Q: [Trap] Why not use very small row groups? | A: Each has its own dictionaries and statistics. Files grow, and so does the footer.
- Q: [Definition] Parquet against Arrow? | A: Parquet is for storage, compact and encoded. Arrow is the layout in memory, ready to compute.
- Q: [Definition] What is vectorized execution? | A: The engine processes batches of column values, not single rows.
- Q: [Modeling] Why real types instead of text? | A: Correct comparisons, useful statistics and no parsing. Size is the smaller reason.
- Q: [Rule] Usual size of a Parquet file in a lake? | A: About 128 MB to 1 GB.

## References
- [Parquet: file format](https://parquet.apache.org/docs/file-format/)
- [Parquet: encodings](https://parquet.apache.org/docs/file-format/data-pages/encodings/)
- [Apache Arrow: columnar format](https://arrow.apache.org/docs/format/Columnar.html)
