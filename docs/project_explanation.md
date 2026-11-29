# IPLytics — Complete Project Explanation

## 1. Executive summary

IPLytics is an end-to-end Indian Premier League (IPL) cricket analytics project. It profiles and cleans match-level and ball-by-ball CSV data, stores it in MongoDB, analyzes it with MongoDB aggregation pipelines, and presents results in an interactive Streamlit and Plotly dashboard.

The supplied data contains **1,095 matches**, **260,920 delivery records**, and **17 normalized seasons from 2008 through 2024**. The project demonstrates data preparation, document database design, CRUD operations, schema validation, indexes, query-plan benchmarking, analytics, visualization, testing, backup concepts, and future scaling options.

The main learning objective is to show how a document database supports a practical analytics workflow from source files to explainable results. The dashboard is intended for local coursework and demonstration. It is not a production, authenticated, multi-user service.

## 2. Requirements gathered and how the project meets them

The repository identifies this as a Big Data Analytics assignment (BCS714D) and includes a report outline, implementation, and demo script. The original assignment handout or marking rubric is not included in the repository, so this is a consolidated requirements list based on those project materials and the implemented scope. If the instructor supplied exact wording or additional criteria, use that handout as the final authority.

| Requirement | What the project does | Main implementation |
|---|---|---|
| Use a real, structured IPL dataset | Loads match summaries and delivery-level records from two CSV files. | data/matches.csv, data/deliveries.csv |
| Profile and clean the data | Reports columns, types, null counts, seasons, team names, venues, and over range; converts values to BSON-friendly types; normalizes selected aliases and season keys. | scripts/profile_data.py, scripts/import_data.py, docs/data_profile.md |
| Store data in MongoDB | Stores one document per match and one document per delivery in separate collections. | scripts/config.py, scripts/import_data.py |
| Demonstrate CRUD | Inserts a marked demo record, reads with filtering/projection/sort, updates documents, and removes its temporary record. | scripts/crud_demo.py |
| Use MongoDB analytics | Implements ten aggregation examples using stages such as $match, $group, $project, $sort, $lookup, and $unwind. | scripts/queries.py |
| Design and compare schemas | Uses referenced match and delivery collections for the main design and builds an optional embedded-match design for comparison. | docs/schema_design.md, scripts/embedded_design.py |
| Validate and search documents | Adds a $jsonSchema validator to matches, demonstrates rejection of an invalid document, and creates a text index for a search example. | scripts/import_data.py, scripts/embedded_design.py |
| Improve and measure query performance | Creates query-supporting indexes and records explain-plan stages, documents/keys examined, returned rows, and execution time before and after indexing. | scripts/indexes.py, scripts/benchmark.py, docs/benchmark_results.csv |
| Demonstrate scale behavior | Can build a 10× synthetic delivery collection to exercise query plans at a larger volume. Synthetic rows are kept separate from the IPL data. | scripts/benchmark.py |
| Provide interactive analysis | Gives users season, team, and player filters and organized views for batting, bowling, team, venue, toss, matchup, and performance questions. | app/dashboard.py |
| Test the result | Checks formulas, imported row counts, domain fields, known season leaders, season filtering, and matchup summaries/outcomes against raw MongoDB deliveries. | tests/test_queries.py |
| Document operation and security | Explains setup, metrics, testing, command side effects, local deployment limits, and vulnerability reporting. | README.md, docs/, SECURITY.md |

### Acceptance criteria for a successful local demonstration

1. MongoDB starts and accepts a connection from the configured MONGO_URI.
2. The importer loads both CSVs into the configured database and verifies collection counts.
3. The analytics scripts return results without connection or aggregation errors.
4. The dashboard displays its connection status, charts, tables, and empty states.
5. Changing filters updates the analyses that support those filters.
6. The matchup summary and delivery-frequency table reconcile to underlying delivery rows.
7. Tests pass against a disposable database containing the supplied data.
8. Benchmarks distinguish real data from generated scale-test data.

## 3. Dataset inventory and provenance

### 3.1 Source datasets

The project uses two CSV files from the **IPL Complete Dataset (2008–2024)** collection. A public listing is available on [Kaggle](https://www.kaggle.com/datasets/patrickb1912/ipl-complete-dataset-20082020). The supplied project copy contains data through the 2024 season; describe this local copy by its measured coverage rather than relying on an older mirror's date range.

| File | Grain | Rows | Columns | Purpose |
|---|---|---:|---:|---|
| data/matches.csv | One record per match | 1,095 | 20 | Match date and season, participating teams, toss, result, venue, player of the match, officials, and target/result metadata. |
| data/deliveries.csv | One record per recorded delivery | 260,920 | 17 | Innings, teams, over and ball position, batter and bowler, runs, extras, and dismissal information. |

The files are related by matches.id = deliveries.match_id. The main import keeps both datasets in MongoDB collections and copies a small set of match attributes onto deliveries for common season and venue queries.

### 3.2 Match fields

The supplied matches.csv fields are:

id, season, city, date, match_type, player_of_match, venue, team1, team2, toss_winner, toss_decision, winner, result, result_margin, target_runs, target_overs, super_over, method, umpire1, umpire2.

The match record answers questions such as who played, who won the toss, what the toss winner chose, who won the match, where and when it took place, and whether a revised target or super over was recorded.

### 3.3 Delivery fields

The supplied deliveries.csv fields are:

match_id, inning, batting_team, bowling_team, over, ball, batter, bowler, non_striker, batsman_runs, extra_runs, total_runs, extras_type, is_wicket, player_dismissed, dismissal_kind, fielder.

The delivery record answers who faced and bowled a ball, which side was batting, where the delivery occurred in an innings, how many runs came from the bat and extras, and whether a dismissal took place.

### 3.4 Optional generated dataset and saved analysis output

- deliveries_big is an optional generated **10× scale-test collection**. It contains replicated delivery records for testing query plans at roughly 2.6 million documents. It is synthetic and must not be described as additional IPL matches or historical data.
- docs/benchmark_results.csv is saved MongoDB explain output. It contains real-CSV rows and synthetic-10× rows, each identified in its dataset field. It is a benchmark report, not another source dataset.
- docs/data_profile.md is a generated data-quality summary, not a separate dataset.

### 3.5 Data quality and coverage

The profiler found 17 source season labels: 2007/08, 2009, 2009/10, 2011–2019, 2020/21, and 2021–2024. The importer derives the normalized season from each match's calendar date, retaining the original label as season_raw. Thus 2007/08 maps to 2008, 2009/10 maps to 2010, and 2020/21 maps to 2020; the separate 2021 season remains 2021.

Important null counts in the supplied CSVs include:

| Field(s) | Missing rows | Interpretation |
|---|---:|---|
| Match city | 51 | Some venues do not have a city value in the source. |
| Match winner / player_of_match | 5 each | No-result or abandoned matches may have no winner or player award. |
| Match method | 1,074 | Most matches did not need a revised-target method. |
| Delivery extras_type | 246,795 | Most deliveries are not extras. |
| Delivery player_dismissed / dismissal_kind | 247,970 each | Most deliveries do not record a dismissal. |
| Delivery fielder | 251,566 | Most deliveries have no fielder recorded for a dismissal. |

The imported delivery over number ranges from 0 to 19. These are zero-based over indexes. Source team names contain aliases which the importer maps to a consistent name, including Delhi Daredevils → Delhi Capitals, Kings XI Punjab → Punjab Kings, Royal Challengers Bangalore → Royal Challengers Bengaluru, and Rising Pune Supergiant → Rising Pune Supergiants. The project profile records 19 distinct source spellings and 15 normalized franchise names.

Venue names are not comprehensively canonicalized. For example, Wankhede Stadium and Wankhede Stadium, Mumbai are separate values. A venue chart compares source venue labels; one physical venue may appear in more than one row. This limits direct venue-to-venue conclusions until a venue alias mapping is added.

## 4. Technology and system architecture

### 4.1 Technology stack

| Layer | Technology | Role |
|---|---|---|
| Language | Python 3.11+ | Import scripts, query helpers, dashboard, and tests. |
| Data preparation | Pandas 3.1.1 | CSV profiling, null handling, type conversion, deduplication, and enrichment. |
| Database driver | PyMongo 4.20.2 | MongoDB connection, writes, indexes, and aggregation calls. |
| Database | MongoDB Community Server | Document storage, validation, lookup, aggregation, and explain plans. |
| Dashboard | Streamlit 1.67.0 | Interactive web interface and user controls. |
| Charts | Plotly 7.2.0 | Interactive bars, lines, scatter, and heatmap. |
| Configuration | python-dotenv 1.2.4 | Loads local .env settings such as MONGO_URI and DB_NAME. |
| Verification | pytest 9.2.0, pip-audit in CI | Automated logic/data checks and dependency audit. |

Package versions are pinned in requirements.txt.

### 4.2 Data flow

1. matches.csv and deliveries.csv are profiled and cleaned with Pandas.
2. PyMongo writes BSON-compatible records in batches to MongoDB.
3. MongoDB stores match and delivery documents in separate collections.
4. Aggregation pipelines filter, join, group, sort, and calculate metrics.
5. Query results become Pandas DataFrames for display.
6. Streamlit renders metrics, charts, and tables; Plotly provides the interactive visualizations.
7. Explain-plan benchmarks save database performance details to a CSV file.

The dashboard is the user-facing layer. MongoDB collections and aggregation functions are the analysis layer. There is no project-owned REST API.

## 5. End-to-end project workflow

### Step 1 — Inspect and profile the input files

scripts/profile_data.py reads the two CSVs and writes docs/data_profile.md. This confirms row counts, field names, data types, nulls, team and venue spellings, source seasons, and the over-index range before database design is applied.

### Step 2 — Clean, normalize, and enrich the data

scripts/import_data.py uses Pandas to:

1. Read the supplied files and remove exact duplicate rows.
2. Convert identifiers, counts, run values, and wicket flags to integers; convert match dates to dates; and coerce numeric result/target fields.
3. Convert pandas/NumPy values and missing entries into values PyMongo can store safely, preserving missing data as BSON null.
4. Keep the original season label and calculate the normalized season from the match date.
5. Standardize the four franchise aliases listed above.
6. Copy each match's normalized season, venue, and date to its deliveries using the match ID.
7. Derive the phase label and legal-ball flag.

### Step 3 — Load MongoDB in batches and verify counts

The default database name is IPLytics and the main collections are matches and deliveries. The importer writes batches of 50,000 documents. It replaces the configured collections, applies the match validator, and compares final MongoDB counts with the cleaned DataFrame row counts.

**Important:** importing replaces the configured matches and deliveries collections. Use a disposable database such as IPLytics_dev or IPLytics_test if you need to preserve another database.

### Step 4 — Demonstrate CRUD and database features

- The CRUD demo creates a marked temporary record, performs read/filter/projection/sort and update examples, then removes its temporary records.
- The match collection validator requires key match fields and BSON types.
- The embedded-design demonstration builds matches_embedded, compares two access patterns, tests an invalid match insert, and exercises text search on player-of-the-match and venue data.
- Index creation adds single-field, compound, and text indexes for common query patterns.

### Step 5 — Run MongoDB analyses

Each reusable query builds an aggregation pipeline and returns a Pandas DataFrame. This keeps filtering and grouping close to stored data while allowing the dashboard to chart or table the results.

### Step 6 — Explore results in the dashboard

The Streamlit app connects to MongoDB, loads season/team/player choices, and shows a sidebar with shared filters. Query results and filter dimensions use a five-minute cache. Expandable pipeline details make each result's MongoDB stages inspectable.

### Step 7 — Benchmark and validate

The benchmark records MongoDB explain statistics before and after query-supporting indexes. The test suite checks core formulas and database-integrated assumptions. GitHub Actions runs tests against an ephemeral MongoDB service, with a separate pinned-dependency audit.

## 6. MongoDB data model

### 6.1 Main design: referenced collections with small denormalized fields

Design A is the primary implementation:

- matches: one document per match. The source match id is the match identifier. The normalized season is numeric, the date is a BSON date, and season_raw preserves the source season string.
- deliveries: one document per delivery. match_id identifies the parent match. The delivery includes season, venue, and date copied from the match, plus derived phase and is_legal_ball.

Illustrative document shapes:

    // matches
    {
      id: 335982,
      season: 2008,
      season_raw: "2007/08",
      date: ISODate("2008-04-18T00:00:00Z"),
      team1: "Royal Challengers Bengaluru",
      team2: "Kolkata Knight Riders",
      winner: "Kolkata Knight Riders",
      venue: "M Chinnaswamy Stadium"
    }

    // deliveries
    {
      match_id: 335982,
      season: 2008,
      venue: "M Chinnaswamy Stadium",
      inning: 1,
      over: 0,
      ball: 1,
      batter: "SC Ganguly",
      bowler: "P Kumar",
      batsman_runs: 0,
      extra_runs: 1,
      total_runs: 1,
      extras_type: "legbyes",
      is_wicket: 0,
      phase: "powerplay",
      is_legal_ball: true
    }

This model keeps deliveries independently queryable and avoids storing an entire match innings as a large nested document. The trade-off is repeated match metadata in deliveries; it makes common season/venue analyses simpler and avoids a lookup for every delivery query.

### 6.2 Alternative design: embedded match documents

scripts/embedded_design.py builds a comparison collection with innings and deliveries nested under a match. It is useful to compare “fetch one match and its balls” with “aggregate many balls across a season.” The repository reports 1,095 embedded match documents and a largest document of 119,389 bytes, well below MongoDB's 16 MiB BSON document limit. Embedding can simplify whole-match reads, but larger documents increase read/update costs and constrain growth.

### 6.3 Schema, index, and database constraints

- A $jsonSchema validator protects required match fields and their BSON types.
- Delivery indexes: batter, bowler, (season, batter), (season, bowler), and (match_id, inning, over).
- Match indexes: season, venue, and a text index over player_of_match and venue.
- Indexes help matching/sorting patterns but use storage and add write-maintenance work.
- The code demonstrates MongoDB aggregation instead of deprecated mapReduce. A $group plus accumulators expresses the same “group records, sum a value” idea for the batter-runs example.

## 7. Cricket metric definitions and calculation rules

| Metric/concept | Project definition |
|---|---|
| Batter runs | Sum of batsman_runs. These are runs credited to the batter, excluding extras. |
| Delivery total runs | total_runs, combining batter runs and extras on that delivery. |
| Balls faced | Count of batter deliveries excluding wides. The matchup summary uses a case-insensitive wide check. |
| Delivery count | Count of raw delivery records. It includes wide deliveries, since they are recorded events. |
| Strike rate | Batter runs ÷ balls faced × 100. Returns 0 if balls faced is 0. |
| Bowler-credited wicket | A dismissal excluding run out, retired hurt, and obstructing the field. |
| Bowling runs conceded | The query uses total runs except byes and leg-byes, which are not charged to the bowler. |
| Economy rate | Bowler runs conceded ÷ legal balls × 6. |
| Legal delivery | Wides and no-balls are illegal; byes and leg-byes are legal for the legal-ball count. |
| Phase | Raw overs 0–5 = powerplay; 6–14 = middle; 15–19 = death. The raw over indexes are zero-based. |
| Batter average | Batter runs ÷ dismissals. |
| First-innings venue score | Sum of total_runs for inning 1 within a match, then average by venue label. |
| Toss-winner win rate | Matches where winner equals toss_winner divided by matches with a winner, expressed as a percentage. |
| Chasing win rate | Second-innings batting team equals match winner. A match without a recorded winner is excluded. |

### Why the matchup outcome table does not sum to batter runs

The matchup page reports two intentionally different quantities:

- The summary **Batter runs** totals batsman_runs.
- The **Delivery outcomes** table groups deliveries by total_runs, extra type, and wicket indicator. Its **Deliveries** value counts matching deliveries in each group.

For example, the verified V Kohli versus R Ashwin matchup across 2008–2024 contains **153 delivery records**. The batter summary is **179 batter runs**, **145 balls faced**, **1 dismissal**, and a **123.45 strike rate**. The grouped outcome table's total_runs sum is **192** because those deliveries include **12 wide runs and 1 leg-bye run** in addition to the batter's 179. Eight wide deliveries are present, counted in the outcome table but not as balls faced. Therefore, summing the **Deliveries** column should recover 153, while summing **Total runs** should recover 192; neither table is intended to be a batter scorecard.

## 8. Analytics implemented

### 8.1 Ten reusable MongoDB aggregation examples

1. **Top run scorer by season** — sums batsman_runs by season and batter, then selects each season's highest total.
2. **Top wicket taker by season** — counts dismissals by bowler and season after excluding dismissal kinds that are not credited to the bowler.
3. **Batter versus bowler matchup** — summarizes runs, balls faced, credited dismissals, and strike rate for a selected pair.
4. **Death-over economy** — groups overs 15–19, counts legal balls, removes bowlers below a minimum legal-ball threshold, and ranks by economy.
5. **Venue first-innings scores** — totals each match's first innings and averages that score by source venue label.
6. **Toss impact** — compares match wins by toss decision and computes the overall share of toss winners who also won the match.
7. **Chasing versus defending** — looks up match winners for second-innings batting teams and compares chase and defense outcomes.
8. **Team scoring by phase** — calculates team runs per six legal balls for powerplay, middle, and death phases.
9. **Winner versus loser runs with $lookup** — totals each team's first-two-innings runs, joins the match winner, and compares winning and losing innings.
10. **MapReduce-style batter run grouping** — demonstrates a map/group/accumulate pattern using modern $group, sorting, and limiting.

### 8.2 Additional dashboard analyses

- Overall top batters by runs, with balls and strike rate.
- One selected player's season-by-season runs, average, strike rate, fifties, and hundreds.
- Batter average versus strike rate scatter plot; point size represents runs and hover text identifies the batter. Batters need at least 500 balls in the selected period.
- Overall credited wicket leaders.
- Death-over economy table.
- Team wins by selected seasons.
- Toss win totals by chosen action.
- A season-filtered aggregation explorer with example pipelines.
- An index-plan performance view from the saved benchmark CSV.

## 9. Dashboard pages and chart guide

The dashboard has six top-level sections. The season slider applies across the dashboard; the team filter applies where a result contains team-level data; the player filter focuses batting and bowling leaderboards. Matchups has its own batter/bowler selectors. Team/season/player selections are visible in the page context.

| Section / visualization | What it shows | How to read it |
|---|---|---|
| **Overview — KPI cards** | Match count, delivery count, number of seasons, and number of teams for the selected period. | A quick check of the volume represented by the current selection. |
| **Overview — matches by season bar chart** | Match rows grouped by normalized calendar season. | A higher bar means more recorded matches in that season. |
| **Overview — team wins horizontal bar chart** | Match wins by winning team for the selected period. | Ties/no-results without a winner are not counted as wins. |
| **Batting — leading run scorers horizontal bars** | Batter runs using batsman_runs. | Ranking is based on runs, not deliveries faced. |
| **Batting — selected player line chart** | The selected player's seasonal runs; defaults to V Kohli. | Each point is that player's run total for one season. |
| **Batting — average versus strike-rate scatter** | Average on the vertical axis, strike rate on the horizontal axis, point size by runs. | Compare scoring speed and average together. A 500-ball minimum reduces very small samples. |
| **Bowling — credited wicket horizontal bars** | Bowler wicket totals after dismissal-kind exclusions. | Rankings follow the project's credited-wicket rules. |
| **Bowling — death-over economy table** | Runs conceded, legal deliveries, and economy for qualified bowlers. | Lower economy means fewer runs conceded per six legal balls. At least 60 legal balls are required. |
| **Teams & venues / Team analysis — chasing vs defending bar chart** | Match wins by chase or defense, expressed as percentages. | Compare results in this dataset; it does not prove the strategy caused a win. |
| **Teams & venues / Team analysis — phase heatmap** | Run rate for each team in each innings phase. | Darker cells represent a higher run rate. A missing cell may mean no data for that team-phase selection. |
| **Teams & venues / Venues & toss — venue horizontal bars** | Average first-innings total at up to 20 venue labels. | Compare averages and check match counts; venue strings are not fully canonicalized. |
| **Teams & venues / Venues & toss — toss decision bars** | Toss-winner match win percentage for teams that chose to bat or field. | Observed percentage by choice, not a causal effect of the choice. |
| **Teams & venues / Venues & toss — overall toss table** | Number of matches with a result, toss-winner victories, and toss-winner share. | Shows the denominator behind the overall toss statistic. |
| **Matchups — KPI cards** | Batter runs, balls faced, dismissals, and strike rate against the selected bowler. | Batter runs exclude extras; wides do not count toward balls faced. |
| **Matchups — delivery outcome frequency table** | Count of deliveries grouped by total runs, extra type, and wicket status. | Deliveries is a frequency count. Total runs includes extras and is not expected to equal Batter runs. |
| **Data & performance — aggregation explorer tables** | Output from one of four MongoDB pipelines. | Select season leaders, phase scoring, venue scores, or winner/loser runs; expand the pipeline to see stages. |
| **Data & performance — index benchmark grouped bars** | Execution time by query and index state (before/after). | Lower bars indicate shorter measured time on this machine; read alongside documents/keys examined. |

Charts are for exploration. Formal reporting should include the denominator and metric definition, especially for toss, venue, and player-efficiency comparisons.

## 10. Findings from the supplied project data

These are descriptive findings from the current MongoDB result set. They summarize project calculations; they do not predict future performance or establish that a factor caused an outcome.

### 10.1 Match and result coverage

- The dataset contains **1,095 matches** across 17 normalized seasons.
- Winner-based calculations contain **1,090 matches with a recorded winner**. The other five match rows do not contribute to winner-based calculations.
- The overview ranks the current 15 normalized team labels in the selected season range.

### 10.2 Season leaders

| Season | Leading batter (runs) | Leading bowler (credited wickets) |
|---:|---|---|
| 2008 | SE Marsh (616) | Sohail Tanvir (22) |
| 2009 | ML Hayden (572) | RP Singh (23) |
| 2010 | SR Tendulkar (618) | PP Ojha (21) |
| 2011 | CH Gayle (608) | SL Malinga (28) |
| 2012 | CH Gayle (733) | M Morkel (25) |
| 2013 | MEK Hussey (733) | DJ Bravo (32) |
| 2014 | RV Uthappa (660) | MM Sharma (23) |
| 2015 | DA Warner (562) | DJ Bravo (26) |
| 2016 | V Kohli (973) | B Kumar (23) |
| 2017 | DA Warner (641) | B Kumar (26) |
| 2018 | KS Williamson (735) | AJ Tye (24) |
| 2019 | DA Warner (692) | Imran Tahir (26) |
| 2020 | KL Rahul (676) | K Rabada (32) |
| 2021 | RD Gaikwad (635) | HV Patel (32) |
| 2022 | JC Buttler (863) | YS Chahal (27) |
| 2023 | Shubman Gill (890) | Mohammed Shami (28) |
| 2024 | V Kohli (741) | HV Patel (24) |

The calculated leader is based on runs in the imported delivery records; it is not a separate official award field.

### 10.3 Player and bowling leaders

- **V Kohli** is the all-time leading batter in the imported dataset with **8,014 runs** and a computed strike rate of about **132.05** across **6,069 balls faced**.
- **YS Chahal** leads the current credited-wicket table with **205 wickets**, followed by PP Chawla (192) and DJ Bravo (183).
- **Sohail Tanvir** has the lowest qualifying death-over economy in the saved query result: about **6.82 runs per over** across 103 legal balls. The minimum is 60 legal balls, so sample size should accompany the rate.
- Kohli's best season in this dataset is 2016: **973 runs**, 640 balls, 12 dismissals, average 81.08, strike rate 152.03. His 2024 line is 741 runs from 479 balls, average 61.75, strike rate 154.70.

### 10.4 Toss and innings role

- Of **1,090 matches with a winner**, the toss winner also won **554**, or **50.83%**.
- Teams that chose to bat first won **177 of 390** results in this grouped query (45.38% toss-winner win rate).
- Teams that chose to field first won **377 of 700** results in this grouped query (53.86% toss-winner win rate).
- The second-innings/chasing team won **590 of 1,090** results (54.13%); the defending/first-innings team won the other **500** (45.87%).

These percentages describe the dataset, not the isolated impact of a toss or choice. Ground, season, team strength, match conditions, and other variables are not controlled.

### 10.5 Winning and losing innings

For the 1,090 matches with a recorded winner, the winner's innings averaged **166.33 runs**, compared with **151.84** for the losing side. The lookup query groups first- and second-innings totals by team and excludes matches without a winner.

### 10.6 Venue observations

Among frequently recorded venue labels, the output includes:

- Eden Gardens: 77 records, average first-innings score **160.18**.
- Wankhede Stadium: 73 records, average **166.03**.
- M Chinnaswamy Stadium: 65 records, average **168.06**.
- Wankhede Stadium, Mumbai: 45 records, average **177.11**.

The last two Wankhede labels likely refer to the same physical venue. These values must not be combined or treated as definitive venue rankings until aliases are standardized.

### 10.7 Index benchmark observations

In the saved real-CSV benchmark snapshot, the batter-filter query changed from a **COLLSCAN** examining 260,920 documents to an **IXSCAN** examining 6,236 documents after index creation. Recorded execution time changed from 307 ms to 29 ms in that run. The covered projection examined 0 documents and 497 index keys after indexing.

On the synthetic 10× collection, the corresponding batter filter changed from examining 2,609,200 documents to 62,360. These saved timings are a single-machine snapshot, not a universal performance promise. Scan stage and examined-document counts are generally more portable evidence than elapsed milliseconds.

## 11. Tests, reliability, and operational limits

### Tests implemented

The current suite covers:

- Hand-calculated economy and strike-rate formulas, including zero-ball behavior.
- Season normalization for cross-year source labels.
- MongoDB collection counts against CSV row counts.
- Required delivery team fields and valid phase labels.
- Selected season-leading batters against known references.
- Aggregation explorer season-range behavior.
- V Kohli versus R Ashwin results independently reconciled to raw MongoDB delivery documents, including outcome counts, total runs, extras, wickets, balls faced, dismissals, and strike rate.

The verified local run completed with **7 tests passing**. Integration tests require a running MongoDB instance populated with the supplied dataset. GitHub Actions provisions a disposable MongoDB service for CI.

### Important commands

    # Create the environment and install pinned dependencies
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    Copy-Item .env.example .env

    # Start MongoDB Community Server before import
    # Point .env DB_NAME to a disposable database if preserving other data
    python -m scripts.profile_data
    python -m scripts.import_data
    python -m scripts.crud_demo
    python -m scripts.queries
    python -m scripts.indexes
    python -m scripts.benchmark

    # Tests need an imported disposable database
    $env:DB_NAME = "IPLytics_test"
    python -m scripts.import_data
    python -m pytest -q

    # Start the UI from the project root
    python -m streamlit run app/dashboard.py

The project also provides python -m scripts.reproduce for a one-command reproduction flow. It imports and modifies MongoDB data, creates indexes, writes benchmark output, runs tests, then starts the app; use it only with a disposable development database.

### Database-changing commands

The importer replaces matches and deliveries. The embedded-design demo replaces matches_embedded, modifies the matches validator, and creates a text index. The benchmark drops/recreates its named delivery indexes and overwrites the benchmark CSV. The CRUD demo creates and removes its marked records. Review [testing.md](testing.md) before running these commands against a database containing data to keep.

### Security and deployment limits

The dashboard binds to 127.0.0.1, reads MongoDB settings from local .env, and displays limited error details by default. It has no login or role-based access control and is not designed for public exposure. Use MongoDB authentication, a least-privilege database user, TLS, and restricted network access before remote deployment. See [security.md](security.md).

## 12. Limitations and future improvements

1. **Source provenance:** the dataset has a public Kaggle listing, but the project does not keep a checksum, download date, or version manifest for the exact local files. Preserve those details in future releases so results can be reproduced against an exact data snapshot.
2. **Venue aliases:** canonicalize venue labels before comparing physical grounds.
3. **Historical team identity:** the current alias mapping joins selected franchise name changes; analysis by current franchise can differ from analysis by historical team label.
4. **Analysis depth:** current toss and chase findings are descriptive. Add stratification by season/venue/team or statistical modeling before causal or strategic claims.
5. **Ball rules:** unusual cases such as penalty runs, super overs, and dismissal edge cases should be explicitly tested if adding new cricket metrics.
6. **Production service:** authentication, authorization, audit logging, deployment configuration, and production secret management are outside the current local learning project.
7. **Scaling:** replication and sharding are discussed conceptually in [architecture.md](architecture.md); the local project uses a single MongoDB instance and does not configure a replica set or sharded cluster.
8. **Reproducibility:** benchmark execution times vary with machine, indexes, cache state, and MongoDB version. Keep explain fields and data-volume labels with performance comparisons.

## 13. Conclusion

IPLytics demonstrates a full data-analytics lifecycle using IPL data: inspect the source, clean and normalize it, model it in MongoDB, validate and index the collections, aggregate match and player performance, benchmark query plans, verify outputs with tests, and communicate results in an interactive dashboard.

The key design choice is to keep matches and deliveries in separate collections while copying frequently filtered match attributes onto delivery documents. This preserves independent ball-level analysis while avoiding a join for common season- and venue-based queries. The dashboard makes results accessible, and pipeline expanders make calculations inspectable. Matchup reconciliation provides a concrete example of validating a visible result against raw source records.

## 14. Supporting documentation

- [README and setup](../README.md)
- [Dashboard guide and metric definitions](dashboard_guide.md)
- [Data profile](data_profile.md)
- [Architecture and scaling](architecture.md)
- [Schema design](schema_design.md)
- [Testing and verification](testing.md)
- [Security notes](security.md)
- [Benchmark results](benchmark_results.csv)
- [Faculty demo script](demo_script.md)
- [Report outline](report_outline.md)
- [MongoDB shell cheatsheet](mongosh_cheatsheet.md)
- [Viva questions](viva_questions.md)
- [Backup and restore guide](../scripts/backup_restore.md)
