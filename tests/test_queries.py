"""Smoke and cricket-logic checks for the IPL aggregation queries."""

from pathlib import Path
import sys

import pandas as pd
from pymongo import MongoClient

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from scripts.config import DB_NAME, DELIVERIES_COLLECTION, MATCHES_COLLECTION, MONGO_URI  # noqa: E402
from scripts.queries import (  # noqa: E402
    calculate_economy,
    calculate_strike_rate,
    top_run_scorers_by_season,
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

