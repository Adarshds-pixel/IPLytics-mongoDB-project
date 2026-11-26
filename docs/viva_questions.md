# Likely viva questions

1. **Why MongoDB instead of SQL?** The ball-by-ball data is naturally document-shaped and has flexible event fields; MongoDB stores each delivery as a BSON document and provides aggregation for analysis.
2. **Is MongoDB schema-less?** It is flexible by default, but this project adds a `$jsonSchema` validator for required match fields and types.
3. **Why use two collections?** Match metadata and deliveries have different sizes and access patterns. A match may contain hundreds of deliveries.
4. **Why denormalize season, venue, and date?** Common delivery queries can filter by these fields without joining matches each time.
5. **What is the reference between collections?** `matches.id` corresponds to `deliveries.match_id`.
6. **When would embedding be better?** When child data is bounded and usually read together with its parent document.
7. **What is the MongoDB 16 MiB limit?** A BSON document cannot exceed 16 MiB; the largest embedded match here is about 119 KB.
8. **What does `$match` do?** It filters documents in a pipeline, much like a database query predicate.
9. **What does `$group` do?** It groups documents by a key and computes values using accumulators such as `$sum` and `$avg`.
10. **What does `$project` do?** It selects, renames, or calculates fields in pipeline output.
11. **What does `$lookup` do?** It joins documents from another collection; this project joins delivery aggregates to matches.
12. **Why is `mapReduce` not used?** MongoDB's aggregation pipeline is its modern replacement for these grouped analyses, and `mapReduce` is deprecated.
13. **How does an index help?** It keeps an ordered structure MongoDB can search to find matching documents without scanning the whole collection.
14. **What is a compound index?** One index over multiple ordered fields, such as `(season, batter)`, useful when queries constrain the leading fields.
15. **What is a covered query?** A query whose filter and projection can be answered from index keys without fetching source documents.
16. **What does `COLLSCAN` mean?** MongoDB examined the collection documents to find matches.
17. **What does `IXSCAN` mean?** MongoDB scanned index keys to find matching documents.
18. **What do `totalDocsExamined` and `nReturned` show?** The number of documents checked and the number returned to the next stage or caller.
19. **How are bowler wickets counted?** Dismissals exclude run out, retired hurt, and obstructing the field.
20. **How are legal balls counted?** Wides and no-balls are excluded; byes and leg-byes still count as legal deliveries.
21. **How are bowler runs conceded calculated?** Byes and leg-byes are excluded; economy is conceded runs divided by legal balls times six.
22. **How are batter balls faced calculated?** Wide deliveries are excluded.
23. **What is BSON?** MongoDB's binary document format, which supports typed values such as dates and numeric fields.
24. **What is replication?** Keeping copies of data on multiple MongoDB members for availability and failover.
25. **What is sharding and how could this scale?** Sharding partitions data across servers. A hashed `match_id` is a possible starting shard key for delivery data, subject to testing against the query workload.

## Additional discussion

- **Is 260,920 deliveries truly “big data”?** It is a useful teaching dataset for the assignment, but it is modest for production big-data systems. The project demonstrates the ingestion and query design; the synthetic 10× benchmark illustrates larger scan costs without claiming those replicated rows are real IPL data.
- **What does CAP mean?** In a network partition, a distributed system must trade off between returning consistent results and remaining available on both sides. The local single-node demo does not configure a distributed topology.
- **Why convert dates to BSON dates?** Date-aware sorting and filtering are reliable when dates are stored as typed date values rather than strings.
- **How is season normalized?** The match's calendar year is used, while the original label remains in `season_raw`. That maps `2007/08` to 2008 and keeps the 2020 `2020/21` edition separate from the 2021 edition.
- **What happens if a CSV value is missing?** Pandas missing values are converted to Python `None`, which MongoDB stores as BSON null.
