# Schema design

## Design A: matches and deliveries

The primary design uses two collections in the configured `IPLytics` database:

- `matches`: one document per match, retaining the source `id` as the match identifier corresponding to `deliveries.match_id`. Match dates are BSON dates; season is normalized to the actual match calendar year and the source label is retained as `season_raw`.
- `deliveries`: one document per ball, retaining the source `match_id` and delivery fields. `season`, `venue`, and `date` are copied from the match record so common filters and charts do not need a join. `phase` and `is_legal_ball` are calculated during cleaning.

This is a reference between collections through the match identifier, with small, frequently used match attributes denormalized into each delivery. It avoids embedding a whole match's ball-by-ball records into one BSON document and keeps match-level fields in one authoritative place.

The importer removes exact duplicate CSV rows and replaces the configured collections on every run. It writes in batches of 50,000 documents and verifies the final collection counts against the cleaned CSV row counts. Team aliases are standardized using the mapping in `scripts/config.py`.

Cross-year labels are normalized from each match's parsed date rather than blindly taking the ending year. This maps `2007/08` to 2008, `2009/10` to 2010, and `2020/21` to 2020, keeping the separate 2020 and 2021 IPL seasons distinct. The original label remains in `season_raw`.

## Design B: embedded comparison

`scripts/embedded_design.py` builds `matches_embedded`, with innings and ball records nested into each match document. On this dataset it created 1,095 documents; the largest BSON document was 119,389 bytes and none approached MongoDB's 16 MiB per-document limit. The script times a single-match delivery read and a season-wide run total in both designs. These small local timing differences depend on the machine and cache state; the embedded version repeats ball data inside each match and can make document updates and large-match growth more expensive.

For this demo, Design A keeps deliveries independently addressable and supports indexes on batter, bowler, season, and over keys. Design B can return a match and all its balls in one document read, but larger embedded documents consume more memory per fetch and are constrained by the 16 MiB BSON limit. Embedding is most suitable when child data is bounded and read together; referencing suits the full ball-by-ball collection and cross-match analytics.

## Validation and text search

The `matches` collection uses a `$jsonSchema` validator for required `id`, `season`, `date`, `team1`, and `team2` fields and their BSON types. `scripts/embedded_design.py` demonstrates that MongoDB rejects an invalid insert. The importer reapplies this validator when rebuilding `matches` so repeatable imports preserve the schema rule. A text index on `player_of_match` and `venue` supports the example `$text` search.

Overs in this dataset are 0 through 19. Therefore phase assignment is: powerplay 0–5, middle 6–14, and death 15–19. Wides and no-balls are marked illegal; byes and leg-byes are legal balls. Null CSV values are stored as BSON null.

## Aggregation instead of mapReduce

MongoDB's aggregation pipeline is the modern replacement for deprecated `mapReduce`. The project includes a map-reduce-style example expressed as `$group` plus accumulators: each delivery contributes runs to a batter group, then MongoDB sorts the totals. This retains the conceptual map/group/accumulate flow without using the deprecated command.
