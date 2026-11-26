# IPL Analytics Engine

A student-friendly MongoDB application for storing, cleaning, querying, and visualizing IPL ball-by-ball data. It demonstrates the Big Data Analytics assignment with MongoDB Community Server, PyMongo, Pandas, aggregation pipelines, and a Streamlit/Plotly dashboard.

The tested source files contain 1,095 matches and 260,920 deliveries. The main database is `IPLytics`, with collections named `matches` and `deliveries` (lowercase). The optional `deliveries_big` collection is a synthetic 10× scale test and is not part of the source dataset.

## Architecture

```mermaid
flowchart LR
    A[matches.csv] --> C[pandas cleaning and type conversion]
    B[deliveries.csv] --> C
    C -->|50,000 document batches| D[(MongoDB IPLytics)]
    D --> E[matches collection]
    D --> F[deliveries collection]
    E --> G[MongoDB aggregation pipelines]
    F --> G
    G --> H[Streamlit and Plotly dashboard]
```

See [architecture.md](docs/architecture.md) and [schema_design.md](docs/schema_design.md) for the design and trade-offs.

## Prerequisites

- Python 3.10 or newer
- MongoDB Community Server running locally at `mongodb://localhost:27017`
- The supplied `data/matches.csv` and `data/deliveries.csv`
- MongoDB Database Tools (`mongodump`/`mongorestore`) only for backup and restore

## Setup on Windows

Open PowerShell in the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m scripts.reproduce
```

The fifth command reruns the profile, imports and verifies the CSV data, demonstrates CRUD, executes the aggregation queries, creates indexes, benchmarks, runs pytest, and starts the dashboard. Start MongoDB before running it.

If PowerShell blocks virtual environment activation, use `\.venv\Scripts\python.exe -m pip install -r requirements.txt` and run each script with `\.venv\Scripts\python.exe`.

Start the MongoDB Community Server service from Windows Services, then check the configuration in `.env`:

```text
MONGO_URI=mongodb://localhost:27017
DB_NAME=IPLytics
```

## Setup on Linux or macOS

Install MongoDB Community Server using the official instructions for your distribution, start the local MongoDB service, then run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

The `.env` defaults point to the same local MongoDB URI and `IPLytics` database.

For a one-command flow on Linux/macOS after setup, run `python -m scripts.reproduce`.

## Run the project

Run these commands from the project root. The importer replaces only the configured `matches` and `deliveries` collections with a clean copy of the CSV data. Re-running it is safe and restores the `matches` schema validator.

```powershell
python -m scripts.profile_data
python -m scripts.import_data
python -m scripts.crud_demo
python -m scripts.queries
python -m scripts.indexes
python -m scripts.benchmark
python -m pytest -q
streamlit run app/dashboard.py
```

On Linux/macOS, use the same Python commands after activating the virtual environment. Open the local Streamlit address printed in the terminal.

Optional 10× synthetic scale test (creates `IPLytics.deliveries_big`, about 2.6 million documents):

```powershell
python -m scripts.benchmark --build-big
```

To rebuild the embedded-schema comparison and demonstrate validation and text search:

```powershell
python -m scripts.embedded_design
```

### Mongo shell CRUD demo

Equivalent `mongosh` commands are in [mongosh_cheatsheet.md](docs/mongosh_cheatsheet.md). The Python CRUD demo removes its marked temporary record even if a later operation fails.

### What the dashboard contains

1. Overview: matches, deliveries, seasons, teams, matches by season, and team wins.
2. Batting: leading scorers, a selected player's season runs, and average versus strike rate.
3. Bowling: credited wickets and death-over economy.
4. Venues and Toss: first-innings venue averages and toss impact.
5. Matchup Explorer: batter/bowler totals and ball outcomes.
6. Team Analysis: chasing versus defending win rates and phase run rates.
7. Performance: explain statistics before and after indexes.
8. Data Explorer: aggregation examples and query results.

Each tab shows a MongoDB pipeline in an expander. The season, team, and player controls are in the sidebar.

## Tests and checks

```powershell
python -m pytest -q
```

The tests check that MongoDB counts match both CSVs, team and phase fields are valid, the economy and strike-rate formulas return hand-calculated values, and Orange Cap-style leaders match known season results. Season years use each match's calendar date, so the source labels `2020/21` and `2021` stay separate.

The live benchmark is saved in [benchmark_results.csv](docs/benchmark_results.csv). It records stage, documents and keys examined, result count, and execution time. The synthetic rows are explicitly labeled `synthetic 10x`.

## Backup and restore

See [backup_restore.md](scripts/backup_restore.md) for `mongodump` and `mongorestore` commands.

## Troubleshooting

- **MongoDB is not reachable:** start the MongoDB Community Server service and verify `MONGO_URI` in `.env`. The scripts use a short connection timeout and print a friendly message.
- **Port 27017 is already in use:** another MongoDB process may already be running. Check its connection string and avoid starting a second server on the same port.
- **CSV file is missing:** put both files in `data/` with the exact names `matches.csv` and `deliveries.csv`. The profiler and importer report the missing filename.
- **Dashboard has no data:** run `python -m scripts.import_data` and confirm the database is named `IPLytics` and the collections are lowercase `matches` and `deliveries`.
- **Backup commands are unavailable:** install MongoDB Database Tools; they are separate from the Python packages.

## Assignment explanation

MongoDB's aggregation pipeline is used for every analysis. It replaces deprecated `mapReduce` for these grouped analyses; the project includes a `$group` plus accumulator example to explain the old map-and-reduce idea. Bowling wickets exclude run outs, retired hurt, and obstructing the field; bowler runs exclude byes and leg-byes; legal balls exclude wides and no-balls; batter balls faced exclude wides. Overs in this dataset are 0–19, mapped to powerplay 0–5, middle 6–14, and death 15–19.

The synthetic scale test is labeled as synthetic because repeated rows are generated only to demonstrate query plans at multi-million-document scale. It is not represented as additional IPL data.
