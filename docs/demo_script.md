# Faculty demo script (5–7 minutes)

## Before the demo

Start the local MongoDB service. In PowerShell, open the project folder, activate the virtual environment, and confirm `.env` points to `IPLytics`. The CSVs should be present in `data/`.

## 0:00–1:00 — Explain the data and schema

```powershell
python -m scripts.profile_data
```

Say: “I profiled the actual CSV files before designing the import. They contain 1,095 matches and 260,920 deliveries. Overs use 0–19, and season strings such as `2007/08` are retained in `season_raw` while the season uses the match's calendar year, 2008.”

## 1:00–2:00 — Load and verify MongoDB

```powershell
python -m scripts.import_data
```

Say: “Pandas cleans and converts the source data, then PyMongo inserts batches of 50,000 documents. Match metadata needed for common charts is denormalized onto each delivery. The importer verifies MongoDB counts against the cleaned source rows and standardizes franchise aliases.”

## 2:00–3:00 — Demonstrate CRUD and analytics

```powershell
python -m scripts.crud_demo
python -m scripts.queries
```

Say: “The CRUD example inserts a marked sample match, reads it with a projection and sort, updates one and many documents, then removes the temporary data. The analysis examples use aggregation stages such as `$match`, `$group`, `$project`, and `$lookup`. The code excludes non-bowler dismissals and applies legal-ball rules.”

## 3:00–4:00 — Show indexes and measured performance

```powershell
python -m scripts.indexes
python -m scripts.benchmark
```

Say: “The benchmark asks MongoDB for `executionStats` with the same query before and after indexing. On this machine, the real-data batter query moved from a collection scan of 260,920 documents to an index scan of 6,236. The covered projection examined zero documents.”

Optional multi-million-document demonstration (takes longer to build):

```powershell
python -m scripts.benchmark --build-big
```

Say: “This 10× collection is synthetic test data, clearly labeled in the report; it demonstrates how query plans behave as the document count grows.”

## 4:00–6:30 — Explore dashboard and schema choices

```powershell
streamlit run app/dashboard.py
```

Open the local address. Show Overview, Batting, Bowling, Teams & venues, Matchups, and Data & performance. In Teams & venues, show Team analysis and Venues & toss; in Data & performance, show Aggregation explorer and Index performance. Expand a pipeline and explain that MongoDB produced the displayed results. Close with the Design A/Design B trade-off: referencing keeps ball records independently queryable; embedding can return a whole match at once but increases document size and faces MongoDB's 16 MiB limit.

## Backup plan

- If MongoDB is unavailable, show `docs/data_profile.md`, `docs/benchmark_results.csv`, and the query and dashboard code; clearly state that live database results could not be refreshed.
- If the dashboard cannot start, run `python -m scripts.queries` in the terminal and show the saved benchmark CSV.
- If time is short, skip the optional synthetic collection build; its previously recorded results are in the benchmark CSV.
