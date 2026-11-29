# Project report outline

1. **Title page and course details** — Big Data Analytics (BCS714D), IPL Analytics Engine, student/team details.
2. **Problem statement and objectives** — Connect to the assignment: store, process, and analyze IPL ball-by-ball data with MongoDB.
3. **Dataset description** — Source, files, row counts, observed columns, data profile, nulls, over range, seasons, franchises, and venues. Use [project_explanation.md](project_explanation.md) and [data_profile.md](data_profile.md) as references. Insert a screenshot of the data profile.
4. **Technology stack and architecture** — Python, Pandas, PyMongo, local MongoDB, Streamlit, and Plotly. Insert the Mermaid architecture diagram from `docs/architecture.md`.
5. **Schema design** — Design A collections and denormalized fields; Design B embedded comparison; season, phase, legal-ball, and team-name cleaning choices. Insert a sample MongoDB document screenshot.
6. **Data import and CRUD** — Batch loading, duplicate removal, null conversion, count verification, franchise normalization, and CRUD walkthrough. Insert terminal screenshots.
7. **Aggregation analysis** — Describe the 10 required queries, all-time leaderboards, and player profile. Include representative MongoDB pipelines and real result screenshots.
8. **Indexes and performance** — Index definitions, explain fields, real-data and synthetic-scale results. Insert a chart/table from `docs/benchmark_results.csv` and explain COLLSCAN/IXSCAN.
9. **Dashboard** — Explain the six top-level sections (Overview, Batting, Bowling, Teams & venues, Matchups, and Data & performance), the nested views, and sidebar controls. Insert screenshots of Overview, Matchups, Team analysis, and Index performance.
10. **Testing and validation** — Test command and results, Orange Cap cross-checks, data counts, `$jsonSchema` rejection, and text search.
11. **Backup, limitations, and future scaling** — `mongodump`/`mongorestore`, 16 MiB document size, modest dataset scale, and conceptual replication/sharding discussion.
12. **Conclusion** — Summarize what was stored, processed, analyzed, and demonstrated.
13. **References and appendix** — Dataset citation, setup commands, query output, and viva preparation.
