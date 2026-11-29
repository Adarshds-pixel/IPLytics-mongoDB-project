"""Smoke and cricket-logic checks for the IPL aggregation queries."""

from collections import Counter
from pathlib import Path
import sys

import pandas as pd
from pymongo import MongoClient

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from scripts.config import DB_NAME, DELIVERIES_COLLECTION, MATCHES_COLLECTION, MONGO_URI  # noqa: E402
from scripts.queries import (  # noqa: E402
    EXCLUDED_BOWLER_DISMISSALS,
    batter_bowler_matchup,
    batter_bowler_outcomes,
    calculate_economy,
    calculate_strike_rate,
    top_run_scorers_by_season,
    winner_loser_runs_lookup,
)
from scripts.import_data import normalize_season  # noqa: E402


def test_known_economy_and_strike_rate_values() -> None:
    """Check the standard formulas with a small hand-calculated example."""
    assert calculate_economy(42, 36) == 7.0
    assert calculate_strike_rate(30, 20) == 150.0
    assert calculate_economy(10, 0) == 0.0
    assert calculate_strike_rate(10, 0) == 0.0


def test_season_normalization_keeps_cross_year_editions_distinct() -> None:
    """Use match calendar dates to avoid merging the 2020/21 and 2021 seasons."""
    assert normalize_season("2007/08", pd.Timestamp("2008-04-18")) == 2008
    assert normalize_season("2009/10", pd.Timestamp("2010-03-12")) == 2010
    assert normalize_season("2020/21", pd.Timestamp("2020-09-19")) == 2020
    assert normalize_season("2021", pd.Timestamp("2021-04-09")) == 2021


def test_import_counts_match_csv_rows() -> None:
    """Ensure the current imported collections cover every source row."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    database = client[DB_NAME]
    try:
        assert database[MATCHES_COLLECTION].count_documents({}) == len(
            pd.read_csv(ROOT_DIR / "data" / "matches.csv")
        )
        assert database[DELIVERIES_COLLECTION].count_documents({}) == len(
            pd.read_csv(ROOT_DIR / "data" / "deliveries.csv")
        )
    finally:
        client.close()


def test_delivery_teams_and_phases_are_valid() -> None:
    """Check that imported ball documents have teams and valid phases."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    deliveries = client[DB_NAME][DELIVERIES_COLLECTION]
    try:
        assert deliveries.count_documents({"batting_team": {"$in": [None, ""]}}) == 0
        assert deliveries.count_documents({"bowling_team": {"$in": [None, ""]}}) == 0
        assert deliveries.count_documents({"batting_team": {"$exists": False}}) == 0
        assert deliveries.count_documents({"bowling_team": {"$exists": False}}) == 0
        assert set(deliveries.distinct("phase")) == {"powerplay", "middle", "death"}
    finally:
        client.close()


def test_recent_orange_cap_cross_checks() -> None:
    """Cross-check recent season leaders against published Orange Cap facts."""
    actual = top_run_scorers_by_season().set_index("season")["player"].to_dict()
    # Official IPL references: IPL 2022 Jos Buttler Orange Cap video; IPL 2024
    # match report describes Virat Kohli as the current Orange Cap holder.
    assert actual[2022] == "JC Buttler"
    assert actual[2023] == "Shubman Gill"
    assert actual[2024] == "V Kohli"
    assert actual[2020] == "KL Rahul"
    assert actual[2021] == "RD Gaikwad"


def test_data_explorer_queries_respect_selected_season_range() -> None:
    """Season-scoped explorer queries must use only the selected season."""
    leaders = top_run_scorers_by_season(2022, 2024)
    assert set(leaders["season"].astype(int)) == {2022, 2023, 2024}

    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    database = client[DB_NAME]
    try:
        matches = {
            match["id"]: match["winner"]
            for match in database[MATCHES_COLLECTION].find(
                {"season": 2024, "winner": {"$ne": None}},
                {"_id": 0, "id": 1, "winner": 1},
            )
        }
        runs_by_match_and_team: dict[tuple[int, str], int] = {}
        for row in database[DELIVERIES_COLLECTION].find(
            {"season": 2024, "inning": {"$lte": 2}},
            {"_id": 0, "match_id": 1, "batting_team": 1, "total_runs": 1},
        ):
            key = (row["match_id"], row["batting_team"])
            runs_by_match_and_team[key] = runs_by_match_and_team.get(key, 0) + row["total_runs"]

        groups: dict[str, list[int]] = {"winner": [], "loser": []}
        for (match_id, team), runs in runs_by_match_and_team.items():
            winner = matches.get(match_id)
            if winner:
                groups["winner" if team == winner else "loser"].append(runs)
        expected = {
            result_type: (len(scores), round(sum(scores) / len(scores), 2), sum(scores))
            for result_type, scores in groups.items()
        }
        actual = winner_loser_runs_lookup(2024, 2024)
        observed = {
            row.result_type: (int(row.innings), float(row.average_runs), int(row.total_runs))
            for row in actual.itertuples()
        }
        assert observed == expected
    finally:
        client.close()


def test_matchup_summary_and_delivery_outcomes_match_raw_mongodb_rows() -> None:
    """Verify the matchup dashboard aggregates against raw deliveries independently."""
    batter, bowler = "V Kohli", "R Ashwin"
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    deliveries = client[DB_NAME][DELIVERIES_COLLECTION]
    try:
        raw_rows = list(deliveries.find(
            {"batter": batter, "bowler": bowler, "season": {"$gte": 2008, "$lte": 2024}},
            {"_id": 0, "batsman_runs": 1, "total_runs": 1, "extras_type": 1,
             "is_wicket": 1, "player_dismissed": 1, "dismissal_kind": 1},
        ))
        assert raw_rows, "The imported IPL data must contain the matchup fixture."

        expected_outcomes = Counter(
            (
                row.get("total_runs", 0),
                row.get("extras_type") or "none",
                int(row.get("is_wicket", 0) or 0),
            )
            for row in raw_rows
        )
        actual_outcomes = batter_bowler_outcomes(batter, bowler, 2008, 2024)
        actual_groups = {
            (int(row.runs), str(row.extras_type), int(row.is_wicket or 0)): int(row.balls)
            for row in actual_outcomes.itertuples()
        }
        assert dict(expected_outcomes) == actual_groups
        assert sum(actual_groups.values()) == len(raw_rows)

        expected_runs = sum(row.get("batsman_runs", 0) for row in raw_rows)
        expected_balls = sum((row.get("extras_type") or "").lower() != "wides" for row in raw_rows)
        expected_dismissals = sum(
            row.get("player_dismissed") == batter
            and row.get("dismissal_kind") not in EXCLUDED_BOWLER_DISMISSALS
            for row in raw_rows
        )
        summary = batter_bowler_matchup(batter, bowler, 2008, 2024).iloc[0]
        assert int(summary["runs"]) == expected_runs
        assert int(summary["balls"]) == expected_balls
        assert int(summary["dismissals"]) == expected_dismissals
        assert round(float(summary["strike_rate"]), 2) == round(expected_runs * 100 / expected_balls, 2)
    finally:
        client.close()

