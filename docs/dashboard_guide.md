# Dashboard guide

Start the dashboard from the project root:

```powershell
python -m streamlit run app/dashboard.py
```

The project configuration binds the local server to `127.0.0.1`. The dashboard reads from the MongoDB database selected by `DB_NAME` in `.env`. It does not provide a custom REST API or authentication layer; the interface is a local Streamlit application.

## Shared filters

- **Season range** filters analyses to the selected calendar years. Cross-year source labels are normalized using each match date; `2020/21` and `2021` remain separate seasons.
- **Team** narrows team wins and phase comparisons where those results contain a team field.
- **Player** focuses the batting and bowling leaderboards where that player has results.
- The **Matchups** section has its own batter and bowler selectors and applies the season range to both the summary and outcome breakdown.

Query results and filter choices are cached for five minutes. The aggregation explorer applies the selected season range to each season based example. MongoDB pipelines are available in the expandable details below their related result.

## Sections

### Overview

Shows matches, deliveries, seasons, and teams for the selected seasons, with match counts by season and teams ranked by wins.

### Batting

Shows leading run scorers, one player's seasonal runs, and a comparison of batting average against strike rate. The summary run totals use `batsman_runs`.

### Bowling

Shows credited wicket leaders and death-over economy. Credited wickets exclude run outs, retired hurt, and obstructing the field. Death-over economy uses overs 15–19 and requires at least 60 legal balls.

### Teams & venues

The **Team analysis** view compares chasing and defending outcomes and run rates across powerplay (overs 0–5), middle (6–14), and death (15–19) phases. **Venues & toss** compares first-innings venue scores and toss-winner results.

### Matchups

The summary shows a batter's runs, balls faced, dismissals, and strike rate against a selected bowler.

**Delivery outcomes** groups matching deliveries by total runs on the delivery, extra type, and wicket flag. **Deliveries** is the count of deliveries in that group. It is a frequency breakdown, not a scorecard or chronological ball list.

The two run fields have different meanings:

- **Batter runs** sums `batsman_runs`; it excludes runs credited as extras.
- **Total runs** in the outcome table uses `total_runs`; it includes batter runs plus extras such as wides and leg byes.

Therefore, the outcome table's delivery counts add up to all deliveries in the matchup, while its run total may exceed the batter's run total. Balls faced excludes wides; the delivery outcome count still includes those wide deliveries.

### Data & performance

The **Aggregation explorer** runs selected MongoDB aggregation examples. **Index performance** displays the latest saved explain results in `docs/benchmark_results.csv`. Benchmark timings are machine- and cache-dependent; the optional synthetic 10× collection is generated data, not additional IPL matches.

## Empty states and connection issues

If MongoDB is unavailable, start the MongoDB Community Server and verify `MONGO_URI` in `.env`. If the database has no seasons, import the supplied CSV data into a development database before opening the dashboard. See [testing.md](testing.md) for a safe setup and [security.md](security.md) for deployment limits.
