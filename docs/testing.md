# Testing and verification

## Automated test suite

The suite includes pure calculation checks and MongoDB integration checks. The integration tests expect the configured database to contain the supplied IPL data.

```powershell
python -m pip install -r requirements.txt
$env:DB_NAME = "IPLytics_test"
python -m scripts.import_data
python -m pytest -q
```

Use a disposable local database such as `IPLytics_test`. The importer replaces the `matches` and `deliveries` collections in the configured database. Do not point it at a database containing data you need to keep.

The matchup regression test independently groups raw MongoDB deliveries for V Kohli versus R Ashwin, then compares those groups and the batter summary with the query functions. It checks delivery counts, extras, wicket flags, runs, balls faced, dismissals, and strike rate.

## Continuous integration

GitHub Actions starts a disposable MongoDB service, imports the project CSVs into that service, and runs the same pytest suite. A separate job audits the pinned Python requirements with `pip-audit`. Dependabot checks Python dependencies and GitHub Actions references weekly.

## Live dashboard checks

The Streamlit dashboard has six top-level sections: Overview, Batting, Bowling, Teams & venues, Matchups, and Data & performance. Teams & venues and Data & performance each include two nested views. Open each section and confirm it renders its expected chart or table; test the shared filters and the batter/bowler matchup selectors. MongoDB must be running with the project data loaded.

There are no project-owned REST API endpoints. MongoDB aggregation pipelines are the backend query interface; the dashboard displays them in the related pipeline expanders.

For a local runtime check, run the dashboard and open the address printed by Streamlit. A successful connection indicator confirms the app reached MongoDB. A valid matchup should show its summary and delivery outcome table. The outcome rows are grouped by `total_runs`, `extras_type`, and `is_wicket`, and their delivery counts should equal the raw matching delivery count.

## Other project commands

- `python -m scripts.profile_data` reads the source CSVs and updates `docs/data_profile.md`.
- `python -m scripts.queries` runs the sample aggregation queries.
- `python -m scripts.indexes` creates the documented indexes.
- `python -m scripts.benchmark` removes and recreates only the benchmark's named delivery indexes to measure before/after plans, then overwrites `docs/benchmark_results.csv`.
- `python -m scripts.crud_demo` inserts and removes clearly marked temporary demo records.
- `python -m scripts.embedded_design` replaces `matches_embedded`, changes the validator on `matches`, and creates a text index. Run it only against a disposable development database.

The one-command `python -m scripts.reproduce` flow imports data, runs the demos, updates indexes and benchmark output, runs pytest, then starts Streamlit. It is intended for a disposable local database, not a production database.
