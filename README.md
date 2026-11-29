# IPL Analytics Engine

A student-friendly MongoDB application for storing, cleaning, querying, and visualizing IPL ball-by-ball data. It demonstrates the Big Data Analytics assignment with MongoDB Community Server, PyMongo, Pandas, aggregation pipelines, and a Streamlit/Plotly dashboard.

The supplied source files contain 1,095 matches and 260,920 deliveries. The main database is `IPLytics`, with collections named `matches` and `deliveries` (lowercase). The optional `deliveries_big` collection is a synthetic 10× scale test and is not part of the source dataset. Python dependencies are pinned in `requirements.txt`; Python 3.11 or newer is required.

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

- Python 3.11 or newer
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
```

Start MongoDB Community Server. Before importing, use a dedicated development database in `.env` (for example `DB_NAME=IPLytics_dev`) to preserve any existing database. The importer replaces the configured `matches` and `deliveries` collections. Once setup is complete, `python -m scripts.reproduce` runs the project flow and starts the dashboard; use it only with a disposable local database.

If PowerShell blocks virtual environment activation, use `\.venv\Scripts\python.exe -m pip install -r requirements.txt` and run each script with `\.venv\Scripts\python.exe`.

Start the MongoDB Community Server service from Windows Services, then check the configuration in `.env`:

```text
MONGO_URI=mongodb://localhost:27017
DB_NAME=IPLytics_dev
```

The default `.env.example` uses `IPLytics`; change `DB_NAME` to a disposable database for tests or demonstrations when existing data must be preserved.

## Setup on Linux or macOS

Install MongoDB Community Server using the official instructions for your distribution, start the local MongoDB service, then run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

The `.env` defaults point to the local MongoDB URI and `IPLytics` database. Change `DB_NAME` to a disposable development database before importing if you need to preserve existing data.

For a one-command flow on Linux/macOS after setup, run `python -m scripts.reproduce` against a disposable local database.

## Run the project

Run these commands from the project root against a disposable local database. The importer replaces the configured `matches` and `deliveries` collections with a clean copy of the CSV data and restores the `matches` schema validator.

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

The dashboard groups its analysis into six sections: Overview, Batting, Bowling, Teams & Venues, Matchups, and Data & Performance. Use the sidebar to filter by season, team, and player. MongoDB pipelines are available in expandable details beside related charts and tables. The Matchups guide explains why Batter runs and Total runs can differ when a delivery includes extras. See the [dashboard guide](docs/dashboard_guide.md) for page details and metric definitions.

## Tests and checks

```powershell
$env:DB_NAME = "IPLytics_test"
python -m scripts.import_data
python -m pytest -q
```

The integration tests require MongoDB and an imported dataset. They check CSV-to-database counts, team and phase fields, hand-calculated economy and strike-rate formulas, known season leaders, and matchup results against raw deliveries. Use a disposable database because the importer replaces its `matches` and `deliveries` collections. See [testing.md](docs/testing.md) for test scope and live dashboard checks. GitHub Actions runs the test suite and a pinned-dependency audit on pushes and pull requests.

The live benchmark is saved in [benchmark_results.csv](docs/benchmark_results.csv). It records stage, documents and keys examined, result count, and execution time. The synthetic rows are explicitly labeled `synthetic 10x`.

## Backup and restore

See [backup_restore.md](scripts/backup_restore.md) for `mongodump` and `mongorestore` commands.

## Documentation

- [Complete project explanation](docs/project_explanation.md): requirements, datasets, architecture, analytics, charts, findings, and workflow.
- [Dashboard guide](docs/dashboard_guide.md): sections, filters, and metric definitions.
- [Testing and verification](docs/testing.md): automated tests, CI, and project command side effects.
- [Security notes](docs/security.md) and [security reporting](SECURITY.md).
- [Architecture](docs/architecture.md), [schema design](docs/schema_design.md), and [data profile](docs/data_profile.md).
- [Report outline](docs/report_outline.md), [demo script](docs/demo_script.md), [viva questions](docs/viva_questions.md), and [Mongo shell cheatsheet](docs/mongosh_cheatsheet.md).
- [Backup and restore](scripts/backup_restore.md) and [index benchmark results](docs/benchmark_results.csv).

## Troubleshooting

- **MongoDB is not reachable:** start the MongoDB Community Server service and verify `MONGO_URI` in `.env`. The scripts use a short connection timeout and print a friendly message.
- **Port 27017 is already in use:** another MongoDB process may already be running. Check its connection string and avoid starting a second server on the same port.
- **CSV file is missing:** put both files in `data/` with the exact names `matches.csv` and `deliveries.csv`. The profiler and importer report the missing filename.
- **Dashboard has no data:** run `python -m scripts.import_data` against a disposable database and confirm the configured database name and lowercase `matches` and `deliveries` collections.
- **Backup commands are unavailable:** install MongoDB Database Tools; they are separate from the Python packages.

## Assignment explanation

MongoDB's aggregation pipeline is used for every analysis. It replaces deprecated `mapReduce` for these grouped analyses; the project includes a `$group` plus accumulator example to explain the old map-and-reduce idea. Bowling wickets exclude run outs, retired hurt, and obstructing the field; bowler runs exclude byes and leg-byes; legal balls exclude wides and no-balls; batter balls faced exclude wides. Overs in this dataset are 0–19, mapped to powerplay 0–5, middle 6–14, and death 15–19.

The synthetic scale test is labeled as synthetic because repeated rows are generated only to demonstrate query plans at multi-million-document scale. It is not represented as additional IPL data.
