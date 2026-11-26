# Schema design

## Design A: matches and deliveries

The primary design uses two collections in the configured `IPLytics` database:

- `matches`: one document per match, keyed by the source `id` field and stored as `match_id`-style source data. Match dates are BSON dates; season is normalized to its ending calendar year and the source label is retained as `season_raw`.
- `deliveries`: one document per ball, retaining the source `match_id` and delivery fields. `season`, `venue`, and `date` are copied from the match record so common filters and charts do not need a join. `phase` and `is_legal_ball` are calculated during cleaning.

This is a reference between collections through the match identifier, with small, frequently used match attributes denormalized into each delivery. It avoids embedding a whole match's ball-by-ball records into one BSON document and keeps match-level fields in one authoritative place.

The importer removes exact duplicate CSV rows and replaces the configured collections on every run. It writes in batches of 50,000 documents and verifies the final collection counts against the cleaned CSV row counts. Team aliases are standardized using the mapping in `scripts/config.py`.

Overs in this dataset are 0 through 19. Therefore phase assignment is: powerplay 0–5, middle 6–14, and death 15–19. Wides and no-balls are marked illegal; byes and leg-byes are legal balls. Null CSV values are stored as BSON null.

## Aggregation instead of mapReduce

MongoDB's aggregation pipeline is the modern replacement for deprecated `mapReduce`. The project includes a map-reduce-style example expressed as `$group` plus accumulators: each delivery contributes runs to a batter group, then MongoDB sorts the totals. This retains the conceptual map/group/accumulate flow without using the deprecated command.
