"""Clean and load the IPL CSV files into the configured MongoDB collections."""

from __future__ import annotations

import math
import sys
from datetime import datetime
from typing import Any, Iterable

import pandas as pd
from pymongo.collection import Collection

ROOT_DIR = __import__("pathlib").Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
from scripts.config import (  # noqa: E402
    DB_NAME, DELIVERIES_COLLECTION, MATCHES_COLLECTION, TEAM_NAME_MAP,
    check_connection, DATA_DIR, MONGO_URI,
)
from pymongo import MongoClient  # noqa: E402

BATCH_SIZE = 50_000
TEAM_FIELDS = ("batting_team", "bowling_team", "team1", "team2", "toss_winner", "winner")
BOWLING_EXTRAS = {"byes", "legbyes"}
ILLEGAL_EXTRAS = {"wides", "noballs"}
MATCH_VALIDATOR = {"$jsonSchema": {
    "bsonType": "object",
    "required": ["id", "season", "date", "team1", "team2"],
    "properties": {
        "id": {"bsonType": "int"},
        "season": {"bsonType": "int"},
        "date": {"bsonType": "date"},
        "team1": {"bsonType": "string"},
        "team2": {"bsonType": "string"},
    },
}}


def to_python_value(value: Any) -> Any:
    """Convert pandas/numpy missing and scalar values into BSON-friendly values."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    return value


def normalize_season(value: Any, match_date: Any = None) -> int | None:
    """Return the match's calendar year, preserving each season as a distinct year."""
    if value is None or pd.isna(value):
        return None
    if match_date is not None and not pd.isna(match_date):
        return int(pd.Timestamp(match_date).year)
    text = str(value).strip()
    if "/" not in text:
        return int(float(text))
    start, end = text.split("/", 1)
    if len(end) == 2:
        century = (int(start) // 100) * 100
        year = century + int(end)
        if year < int(start):
            year += 100
        return year
    return int(end)


def read_and_clean() -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """Load files, remove duplicate rows, parse types, and standardize teams."""
    match_path = DATA_DIR / "matches.csv"
    delivery_path = DATA_DIR / "deliveries.csv"
    missing = [str(path) for path in (match_path, delivery_path) if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing required CSV file(s): " + ", ".join(missing))
    matches = pd.read_csv(match_path, low_memory=False)
    deliveries = pd.read_csv(delivery_path, low_memory=False)
    before = len(matches) + len(deliveries)
    matches = matches.drop_duplicates().copy()
    deliveries = deliveries.drop_duplicates().copy()
    removed = before - len(matches) - len(deliveries)

    matches["id"] = pd.to_numeric(matches["id"], errors="raise").astype("int64")
    matches["date"] = pd.to_datetime(matches["date"], errors="raise")
    for column in ("result_margin", "target_runs", "target_overs"):
        matches[column] = pd.to_numeric(matches[column], errors="coerce")
    matches["season_raw"] = matches["season"].astype(str)
    matches["season"] = [
        normalize_season(raw_season, match_date)
        for raw_season, match_date in zip(matches["season_raw"], matches["date"])
    ]
    matches["season"] = matches["season"].astype("int64")

    for column in ("match_id", "inning", "over", "ball", "batsman_runs", "extra_runs", "total_runs", "is_wicket"):
        deliveries[column] = pd.to_numeric(deliveries[column], errors="raise").astype("int64")
    deliveries["match_id"] = deliveries["match_id"].astype("int64")
    changed_values = 0
    for column in ("team1", "team2", "toss_winner", "winner"):
        changed_values += int(matches[column].isin(TEAM_NAME_MAP).sum())
        matches[column] = matches[column].replace(TEAM_NAME_MAP)
    for column in ("batting_team", "bowling_team"):
        changed_values += int(deliveries[column].isin(TEAM_NAME_MAP).sum())
        deliveries[column] = deliveries[column].replace(TEAM_NAME_MAP)

    match_fields = matches.set_index("id")[["season", "season_raw", "venue", "date"]].to_dict("index")
    match_season = {int(key): value["season"] for key, value in match_fields.items()}
    match_venue = {int(key): value["venue"] for key, value in match_fields.items()}
    match_date = {int(key): value["date"] for key, value in match_fields.items()}
    deliveries["season"] = deliveries["match_id"].map(match_season)
    deliveries["venue"] = deliveries["match_id"].map(match_venue)
    deliveries["date"] = deliveries["match_id"].map(match_date)
    deliveries["phase"] = deliveries["over"].map(
        lambda over: "powerplay" if over <= 5 else "middle" if over <= 14 else "death"
    )
    extras = deliveries["extras_type"].fillna("").astype(str).str.lower().str.strip()
    deliveries["is_legal_ball"] = ~extras.isin(ILLEGAL_EXTRAS)
    deliveries.attrs["team_values_changed"] = changed_values
    deliveries.attrs["duplicates_removed"] = removed
    return matches, deliveries, removed


def records_in_batches(frame: pd.DataFrame, size: int = BATCH_SIZE) -> Iterable[list[dict[str, Any]]]:
    """Yield BSON-safe dictionaries in predictable batch sizes."""
    for start in range(0, len(frame), size):
        rows = frame.iloc[start : start + size].to_dict(orient="records")
        yield [{key: to_python_value(value) for key, value in row.items()} for row in rows]


def replace_collection(
    collection: Collection,
    frame: pd.DataFrame,
    validator: dict[str, Any] | None = None,
) -> None:
    """Make a collection match the current CSV snapshot, including empty inputs."""
    collection.drop()
    if validator:
        collection.database.create_collection(collection.name, validator=validator)
    written = 0
    for batch in records_in_batches(frame):
        if batch:
            collection.insert_many(batch, ordered=False)
            written += len(batch)
            print(f"  {collection.name}: inserted {written:,}/{len(frame):,}")


def import_data() -> dict[str, int]:
    """Replace both configured collections and verify imported row counts."""
    matches, deliveries, removed = read_and_clean()
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        database = client[DB_NAME]
        match_collection = database[MATCHES_COLLECTION]
        delivery_collection = database[DELIVERIES_COLLECTION]
        replace_collection(match_collection, matches, MATCH_VALIDATOR)
        replace_collection(delivery_collection, deliveries)
        actual_matches = match_collection.count_documents({})
        actual_deliveries = delivery_collection.count_documents({})
        expected_matches, expected_deliveries = len(matches), len(deliveries)
        if (actual_matches, actual_deliveries) != (expected_matches, expected_deliveries):
            raise RuntimeError(
                "MongoDB row-count verification failed: "
                f"matches {actual_matches}/{expected_matches}, "
                f"deliveries {actual_deliveries}/{expected_deliveries}."
            )
        return {
            "matches": actual_matches,
            "deliveries": actual_deliveries,
            "duplicates_removed": removed,
            "team_values_changed": int(deliveries.attrs["team_values_changed"]),
        }
    finally:
        client.close()


def main() -> None:
    """Run the import and print a concise progress and verification summary."""
    try:
        connected, message = check_connection()
        if not connected:
            print(message)
            raise SystemExit(1)
        print(f"{message} Loading CSV files in batches of {BATCH_SIZE:,}…")
        summary = import_data()
        print(f"Import complete in {DB_NAME}.{MATCHES_COLLECTION} and {DB_NAME}.{DELIVERIES_COLLECTION}.")
        print(f"Verified matches: {summary['matches']:,}; deliveries: {summary['deliveries']:,}.")
        print(f"Duplicate rows removed: {summary['duplicates_removed']:,}.")
        print(f"Team field values standardized: {summary['team_values_changed']:,}.")
    except (FileNotFoundError, ConnectionError, RuntimeError) as exc:
        print(f"Import could not be completed: {exc}")
        raise SystemExit(1) from exc
    except Exception as exc:
        if exc.__class__.__name__ in {"ServerSelectionTimeoutError", "AutoReconnect"}:
            print("MongoDB is not running or cannot be reached. Start MongoDB Community Server and retry.")
            raise SystemExit(1) from exc
        raise


if __name__ == "__main__":
    main()
