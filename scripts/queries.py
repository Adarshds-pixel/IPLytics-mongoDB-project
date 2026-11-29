"""Reusable IPL analysis queries implemented with MongoDB aggregation pipelines."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pandas as pd
from pymongo import MongoClient

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
from scripts.config import (  # noqa: E402
    DB_NAME, DELIVERIES_COLLECTION, MATCHES_COLLECTION, MONGO_URI,
    check_connection,
)

EXCLUDED_BOWLER_DISMISSALS = ["run out", "retired hurt", "obstructing the field"]
_client: MongoClient | None = None


def calculate_economy(runs_conceded: float, legal_balls: int) -> float:
    """Calculate runs conceded per six legal deliveries."""
    return (runs_conceded * 6 / legal_balls) if legal_balls else 0.0


def calculate_strike_rate(runs: float, balls_faced: int) -> float:
    """Calculate batter runs per 100 balls faced."""
    return (runs * 100 / balls_faced) if balls_faced else 0.0


def get_database():
    """Return a lazily opened database handle for this process."""
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    return _client[DB_NAME]


def _dataframe(collection: str, pipeline: list[dict[str, Any]]) -> pd.DataFrame:
    """Run a pipeline and turn its result documents into a DataFrame."""
    return pd.DataFrame(list(get_database()[collection].aggregate(pipeline, allowDiskUse=True)))


def top_run_scorers_by_season(start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Find the highest run scorer in each season (Orange Cap style)."""
    pipeline = []
    if start_season is not None and end_season is not None:
        pipeline.append({"$match": {"season": {"$gte": start_season, "$lte": end_season}}})
    pipeline += [
        {"$group": {"_id": {"season": "$season", "player": "$batter"}, "runs": {"$sum": "$batsman_runs"}}},
        {"$sort": {"_id.season": 1, "runs": -1, "_id.player": 1}},
        {"$group": {"_id": "$_id.season", "player": {"$first": "$_id.player"}, "runs": {"$first": "$runs"}}},
        {"$project": {"_id": 0, "season": "$_id", "player": 1, "runs": 1}},
        {"$sort": {"season": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def top_wicket_takers_by_season() -> pd.DataFrame:
    """Find the leading bowler in each season, excluding non-bowler dismissals."""
    pipeline = [
        {"$match": {"player_dismissed": {"$ne": None}, "dismissal_kind": {"$nin": EXCLUDED_BOWLER_DISMISSALS}}},
        {"$group": {"_id": {"season": "$season", "bowler": "$bowler"}, "wickets": {"$sum": 1}}},
        {"$sort": {"_id.season": 1, "wickets": -1, "_id.bowler": 1}},
        {"$group": {"_id": "$_id.season", "bowler": {"$first": "$_id.bowler"}, "wickets": {"$first": "$wickets"}}},
        {"$project": {"_id": 0, "season": "$_id", "bowler": 1, "wickets": 1}},
        {"$sort": {"season": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def batter_bowler_matchup(batter: str, bowler: str, start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Summarize runs, balls faced, dismissals, and strike rate for a matchup."""
    match_filter: dict[str, Any] = {"batter": batter, "bowler": bowler}
    if start_season is not None and end_season is not None:
        match_filter["season"] = {"$gte": start_season, "$lte": end_season}
    pipeline = [
        {"$match": match_filter},
        {"$group": {
            "_id": None,
            "runs": {"$sum": "$batsman_runs"},
            "balls": {"$sum": {"$cond": [{"$ne": [{"$toLower": {"$ifNull": ["$extras_type", ""]}}, "wides"]}, 1, 0]}},
            "dismissals": {"$sum": {"$cond": [{"$and": [{"$eq": ["$player_dismissed", batter]}, {"$not": [{"$in": ["$dismissal_kind", EXCLUDED_BOWLER_DISMISSALS]}]}]}, 1, 0]}},
        }},
        {"$project": {"_id": 0, "runs": 1, "balls": 1, "dismissals": 1,
                       "strike_rate": {"$cond": [{"$gt": ["$balls", 0]}, {"$multiply": [{"$divide": ["$runs", "$balls"]}, 100]}, 0]}}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def batter_bowler_outcomes(batter: str, bowler: str, start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Break a batter-bowler matchup into runs and delivery outcomes."""
    match_filter: dict[str, Any] = {"batter": batter, "bowler": bowler}
    if start_season is not None and end_season is not None:
        match_filter["season"] = {"$gte": start_season, "$lte": end_season}
    pipeline = [
        {"$match": match_filter},
        {"$group": {"_id": {"runs": "$total_runs", "extras_type": "$extras_type", "is_wicket": "$is_wicket"}, "balls": {"$sum": 1}}},
        {"$project": {"_id": 0, "runs": "$_id.runs", "extras_type": {"$ifNull": ["$_id.extras_type", "none"]}, "is_wicket": "$_id.is_wicket", "balls": 1}},
        {"$sort": {"runs": 1, "extras_type": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def best_death_bowlers(minimum_balls: int = 60, start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Rank death-over bowlers by economy after a minimum legal-ball count."""
    first_match: dict[str, Any] = {"over": {"$gte": 15, "$lte": 19}}
    if start_season is not None and end_season is not None:
        first_match["season"] = {"$gte": start_season, "$lte": end_season}
    pipeline = [
        {"$match": first_match},
        {"$group": {"_id": "$bowler",
                     "runs_conceded": {"$sum": {"$cond": [{"$in": [{"$toLower": {"$ifNull": ["$extras_type", ""]}}, list(BOWLING_EXTRAS)]}, "$batsman_runs", "$total_runs"]}},
                     "legal_balls": {"$sum": {"$cond": ["$is_legal_ball", 1, 0]}}}},
        {"$match": {"legal_balls": {"$gte": minimum_balls}}},
        {"$project": {"_id": 0, "bowler": "$_id", "runs_conceded": 1, "legal_balls": 1,
                       "economy": {"$cond": [{"$gt": ["$legal_balls", 0]}, {"$divide": ["$runs_conceded", {"$divide": ["$legal_balls", 6]}]}, 0]}}},
        {"$sort": {"economy": 1, "legal_balls": -1}}, {"$limit": 20},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


# Keep a single shared definition for bowling extras used above.
BOWLING_EXTRAS = ["byes", "legbyes"]


def venue_analysis(start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Compare venue first-innings average score and matches played."""
    pipeline = []
    if start_season is not None and end_season is not None:
        pipeline.append({"$match": {"season": {"$gte": start_season, "$lte": end_season}}})
    pipeline += [
        {"$match": {"inning": 1}},
        {"$group": {"_id": "$match_id", "first_innings_score": {"$sum": "$total_runs"}, "venue": {"$first": "$venue"}}},
        {"$group": {"_id": "$venue", "average_first_innings_score": {"$avg": "$first_innings_score"}, "matches_played": {"$sum": 1}}},
        {"$project": {"_id": 0, "venue": "$_id", "average_first_innings_score": {"$round": ["$average_first_innings_score", 2]}, "matches_played": 1}},
        {"$sort": {"matches_played": -1, "venue": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def toss_impact(start_season: int | None = None, end_season: int | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Show match win rate by toss decision and the overall toss-winner win share."""
    season_filter = {"season": {"$gte": start_season, "$lte": end_season}} if start_season is not None and end_season is not None else {}
    decision_pipeline = [
        *([{"$match": season_filter}] if season_filter else []),
        {"$match": {"winner": {"$ne": None}}},
        {"$group": {"_id": "$toss_decision", "matches": {"$sum": 1},
                    "wins": {"$sum": {"$cond": [{"$eq": ["$winner", "$toss_winner"]}, 1, 0]}}}},
        {"$project": {"_id": 0, "toss_decision": "$_id", "matches": 1, "toss_wins": "$wins",
                       "win_rate_pct": {"$multiply": [{"$divide": ["$wins", "$matches"]}, 100]}}},
        {"$sort": {"toss_decision": 1}},
    ]
    overall_pipeline = [
        *([{"$match": season_filter}] if season_filter else []),
        {"$match": {"winner": {"$ne": None}}},
        {"$group": {"_id": None, "matches": {"$sum": 1}, "toss_wins": {"$sum": {"$cond": [{"$eq": ["$winner", "$toss_winner"]}, 1, 0]}}}},
        {"$project": {"_id": 0, "matches": 1, "toss_wins": 1, "toss_winner_win_pct": {"$multiply": [{"$divide": ["$toss_wins", "$matches"]}, 100]}}},
    ]
    return _dataframe(MATCHES_COLLECTION, decision_pipeline), _dataframe(MATCHES_COLLECTION, overall_pipeline)


def chasing_vs_defending_win_rate(start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Calculate win rates when each match winner chased or defended."""
    innings_filter: dict[str, Any] = {"inning": 2}
    if start_season is not None and end_season is not None:
        innings_filter["season"] = {"$gte": start_season, "$lte": end_season}
    pipeline = [
        {"$match": innings_filter},
        {"$group": {"_id": "$match_id", "chasing_team": {"$first": "$batting_team"}}},
        {"$lookup": {"from": MATCHES_COLLECTION, "localField": "_id", "foreignField": "id", "as": "match"}},
        {"$unwind": "$match"},
        {"$match": {"match.winner": {"$ne": None}}},
        {"$project": {"outcomes": [
            {"type": "chasing", "won": {"$cond": [{"$eq": ["$match.winner", "$chasing_team"]}, 1, 0]}},
            {"type": "defending", "won": {"$cond": [{"$ne": ["$match.winner", "$chasing_team"]}, 1, 0]}},
        ]}},
        {"$unwind": "$outcomes"},
        {"$group": {"_id": "$outcomes.type", "matches": {"$sum": 1}, "wins": {"$sum": "$outcomes.won"}}},
        {"$project": {"_id": 0, "outcome": "$_id", "wins": 1, "matches": 1,
                       "win_pct": {"$multiply": [{"$divide": ["$wins", "$matches"]}, 100]}}},
        {"$sort": {"outcome": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def phase_run_rate_by_team(start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Compare team scoring rates across powerplay, middle, and death phases."""
    pipeline = []
    if start_season is not None and end_season is not None:
        pipeline.append({"$match": {"season": {"$gte": start_season, "$lte": end_season}}})
    pipeline += [
        {"$addFields": {"phase": {"$switch": {
            "branches": [
                {"case": {"$lte": ["$over", 5]}, "then": "powerplay"},
                {"case": {"$lte": ["$over", 14]}, "then": "middle"},
            ],
            "default": "death",
        }}}},
        {"$group": {"_id": {"team": "$batting_team", "phase": "$phase"}, "runs": {"$sum": "$total_runs"},
                    "legal_balls": {"$sum": {"$cond": ["$is_legal_ball", 1, 0]}}}},
        {"$project": {"_id": 0, "team": "$_id.team", "phase": "$_id.phase", "runs": 1, "legal_balls": 1,
                       "run_rate": {"$cond": [{"$gt": ["$legal_balls", 0]}, {"$multiply": [{"$divide": ["$runs", "$legal_balls"]}, 6]}, 0]}}},
        {"$sort": {"team": 1, "phase": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def winner_loser_runs_lookup(start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Use $lookup to compare each match winner's runs with the opponent's."""
    initial_match: dict[str, Any] = {"inning": {"$lte": 2}}
    if start_season is not None and end_season is not None:
        initial_match["season"] = {"$gte": start_season, "$lte": end_season}
    pipeline = [
        {"$match": initial_match},
        {"$group": {"_id": {"match_id": "$match_id", "team": "$batting_team"}, "runs": {"$sum": "$total_runs"}}},
        {"$lookup": {"from": MATCHES_COLLECTION, "localField": "_id.match_id", "foreignField": "id", "as": "match"}},
        {"$unwind": "$match"},
        {"$match": {"match.winner": {"$ne": None}}},
        {"$project": {"_id": 0, "season": "$match.season", "match_id": "$_id.match_id", "team": "$_id.team", "runs": 1,
                       "result_type": {"$cond": [{"$eq": ["$_id.team", "$match.winner"]}, "winner", "loser"]}}},
        {"$group": {"_id": "$result_type", "innings": {"$sum": 1}, "average_runs": {"$avg": "$runs"}, "total_runs": {"$sum": "$runs"}}},
        {"$project": {"_id": 0, "result_type": "$_id", "innings": 1, "average_runs": {"$round": ["$average_runs", 2]}, "total_runs": 1}},
        {"$sort": {"result_type": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def map_reduce_style_runs_by_batter() -> pd.DataFrame:
    """Illustrate map/reduce-style counting with $group and a sum accumulator."""
    pipeline = [
        {"$group": {"_id": "$batter", "runs": {"$sum": "$batsman_runs"}}},
        {"$sort": {"runs": -1, "_id": 1}}, {"$limit": 10},
        {"$project": {"_id": 0, "batter": "$_id", "runs": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def all_time_top_batters(limit: int = 10, start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Rank batters by career runs and balls faced."""
    pipeline = []
    if start_season is not None and end_season is not None:
        pipeline.append({"$match": {"season": {"$gte": start_season, "$lte": end_season}}})
    pipeline += [
        {"$group": {"_id": "$batter", "runs": {"$sum": "$batsman_runs"},
                    "balls": {"$sum": {"$cond": [{"$ne": [{"$toLower": {"$ifNull": ["$extras_type", ""]}}, "wides"]}, 1, 0]}}}},
        {"$project": {"_id": 0, "batter": "$_id", "runs": 1, "balls": 1,
                       "strike_rate": {"$cond": [{"$gt": ["$balls", 0]}, {"$multiply": [{"$divide": ["$runs", "$balls"]}, 100]}, 0]}}},
        {"$sort": {"runs": -1}}, {"$limit": limit},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def batting_average_strike_rate(start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Compare career batting average and strike rate for regularly seen batters."""
    pipeline = []
    if start_season is not None and end_season is not None:
        pipeline.append({"$match": {"season": {"$gte": start_season, "$lte": end_season}}})
    pipeline += [
        {"$group": {"_id": {"match_id": "$match_id", "batter": "$batter"},
                    "runs": {"$sum": "$batsman_runs"},
                    "balls": {"$sum": {"$cond": [{"$ne": [{"$toLower": {"$ifNull": ["$extras_type", ""]}}, "wides"]}, 1, 0]}},
                    "outs": {"$sum": {"$cond": [{"$and": [{"$eq": ["$player_dismissed", "$batter"]}, {"$eq": ["$is_wicket", 1]}]}, 1, 0]}}}},
        {"$group": {"_id": "$_id.batter", "runs": {"$sum": "$runs"}, "balls": {"$sum": "$balls"}, "outs": {"$sum": "$outs"}}},
        {"$match": {"balls": {"$gte": 500}}},
        {"$project": {"_id": 0, "batter": "$_id", "runs": 1,
                       "average": {"$cond": [{"$gt": ["$outs", 0]}, {"$divide": ["$runs", "$outs"]}, None]},
                       "strike_rate": {"$cond": [{"$gt": ["$balls", 0]}, {"$multiply": [{"$divide": ["$runs", "$balls"]}, 100]}, 0]}}},
        {"$sort": {"runs": -1}}, {"$limit": 100},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def all_time_top_bowlers(limit: int = 10, start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Rank bowlers by credited wickets, excluding dismissals outside bowler control."""
    pipeline = []
    if start_season is not None and end_season is not None:
        pipeline.append({"$match": {"season": {"$gte": start_season, "$lte": end_season}}})
    pipeline += [
        {"$match": {"player_dismissed": {"$ne": None}, "dismissal_kind": {"$nin": EXCLUDED_BOWLER_DISMISSALS}}},
        {"$group": {"_id": "$bowler", "wickets": {"$sum": 1}}},
        {"$sort": {"wickets": -1}}, {"$limit": limit},
        {"$project": {"_id": 0, "bowler": "$_id", "wickets": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


def team_season_wins() -> pd.DataFrame:
    """Count match wins by team and season from the match collection."""
    pipeline = [
        {"$match": {"winner": {"$ne": None}}},
        {"$group": {"_id": {"season": "$season", "team": "$winner"}, "wins": {"$sum": 1}}},
        {"$project": {"_id": 0, "season": "$_id.season", "team": "$_id.team", "wins": 1}},
        {"$sort": {"season": 1, "wins": -1, "team": 1}},
    ]
    return _dataframe(MATCHES_COLLECTION, pipeline)


def team_wins_overall(limit: int = 10, start_season: int | None = None, end_season: int | None = None) -> pd.DataFrame:
    """Rank teams by wins in the selected season range using MongoDB."""
    pipeline = []
    match_filter: dict[str, Any] = {"winner": {"$ne": None}}
    if start_season is not None and end_season is not None:
        match_filter["season"] = {"$gte": start_season, "$lte": end_season}
    pipeline.extend([
        {"$match": match_filter},
        {"$group": {"_id": "$winner", "wins": {"$sum": 1}}},
        {"$project": {"_id": 0, "team": "$_id", "wins": 1}},
        {"$sort": {"wins": -1, "team": 1}}, {"$limit": limit},
    ])
    return _dataframe(MATCHES_COLLECTION, pipeline)


def player_profile(player: str) -> pd.DataFrame:
    """Summarize a player's runs, batting average, strike rate, and 50s/100s by season."""
    pipeline = [
        {"$match": {"$or": [{"batter": player}, {"player_dismissed": player}]}},
        {"$group": {"_id": {"season": "$season", "match_id": "$match_id"},
                    "runs": {"$sum": {"$cond": [{"$eq": ["$batter", player]}, "$batsman_runs", 0]}},
                    "balls": {"$sum": {"$cond": [{"$and": [{"$eq": ["$batter", player]}, {"$ne": [{"$toLower": {"$ifNull": ["$extras_type", ""]}}, "wides"]}]}, 1, 0]}},
                    "outs": {"$sum": {"$cond": [{"$eq": ["$player_dismissed", player]}, 1, 0]}}}},
        {"$group": {"_id": {"season": "$_id.season", "player": player}, "runs": {"$sum": "$runs"},
                    "balls": {"$sum": "$balls"}, "outs": {"$sum": "$outs"},
                    "fifties": {"$sum": {"$cond": [{"$and": [{"$gte": ["$runs", 50]}, {"$lt": ["$runs", 100]}]}, 1, 0]}},
                    "hundreds": {"$sum": {"$cond": [{"$gte": ["$runs", 100]}, 1, 0]}}}},
        {"$project": {"_id": 0, "season": "$_id.season", "player": "$_id.player", "runs": 1,
                       "balls": 1, "outs": 1, "fifties": 1, "hundreds": 1,
                       "average": {"$cond": [{"$gt": ["$outs", 0]}, {"$divide": ["$runs", "$outs"]}, None]},
                       "strike_rate": {"$cond": [{"$gt": ["$balls", 0]}, {"$multiply": [{"$divide": ["$runs", "$balls"]}, 100]}, 0]}}},
        {"$sort": {"season": 1}},
    ]
    return _dataframe(DELIVERIES_COLLECTION, pipeline)


QUERY_FUNCTIONS = [
    ("1. Top run scorer per season", top_run_scorers_by_season),
    ("2. Top wicket taker per season", top_wicket_takers_by_season),
    ("3. Batter versus bowler matchup (example: V Kohli vs SL Malinga)", lambda: batter_bowler_matchup("V Kohli", "SL Malinga")),
    ("4. Death-over economy (minimum 60 legal balls)", best_death_bowlers),
    ("5. Venue first-innings scores", venue_analysis),
    ("6. Toss impact", toss_impact),
    ("7. Chasing versus defending", chasing_vs_defending_win_rate),
    ("8. Team run rate by phase", phase_run_rate_by_team),
    ("9. Winner/loser runs via $lookup", winner_loser_runs_lookup),
    ("10. Map/reduce-style group and accumulate", map_reduce_style_runs_by_batter),
]


def main() -> None:
    """Run every required pipeline and print its result for a terminal demo."""
    connected, message = check_connection()
    if not connected:
        print(message)
        raise SystemExit(1)
    print(message)
    try:
        for title, query in QUERY_FUNCTIONS:
            print(f"\n=== {title} ===")
            result = query()
            if isinstance(result, tuple):
                for part in result:
                    print(part.to_string(index=False) if not part.empty else "No matching records.")
            else:
                print(result.head(20).to_string(index=False) if not result.empty else "No matching records.")
        print("\n=== All-time top 10 batters ===")
        print(all_time_top_batters().to_string(index=False))
        print("\n=== All-time top 10 bowlers ===")
        print(all_time_top_bowlers().to_string(index=False))
        print("\n=== Team wins by season ===")
        print(team_season_wins().head(30).to_string(index=False))
        print("\n=== Virat Kohli player profile ===")
        print(player_profile("V Kohli").to_string(index=False))
    except Exception as exc:
        print(f"Query run failed. Confirm the data import completed. Details: {exc}")
        raise


if __name__ == "__main__":
    main()
