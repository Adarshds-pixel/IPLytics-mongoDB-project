"""Build and compare the embedded schema, validation, and text search examples."""

from __future__ import annotations

import itertools
import sys
import time
from pathlib import Path
from typing import Any

from bson import BSON
from pymongo import ASCENDING, MongoClient
from pymongo.errors import OperationFailure

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
from scripts.config import (  # noqa: E402
    DB_NAME, DELIVERIES_COLLECTION, MATCHES_COLLECTION, MONGO_URI, check_connection,
)

EMBEDDED_COLLECTION = "matches_embedded"
SAMPLE_MATCH_ID = 335982
MAX_BSON_BYTES = 16 * 1024 * 1024


def build_embedded_collection() -> dict[str, int]:
    """Embed each match's innings and deliveries into one document."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        database = client[DB_NAME]
        source_matches = database[MATCHES_COLLECTION]
        source_deliveries = database[DELIVERIES_COLLECTION]
        target = database[EMBEDDED_COLLECTION]
        if source_matches.count_documents({}) == 0 or source_deliveries.count_documents({}) == 0:
            raise RuntimeError("Import the matches and deliveries collections before building Design B.")

        delivery_groups = iter(itertools.groupby(
            source_deliveries.find({}, {"_id": 0}).sort([("match_id", ASCENDING), ("inning", ASCENDING), ("over", ASCENDING), ("ball", ASCENDING)]),
            key=lambda row: row["match_id"],
        ))
        current_group = next(delivery_groups, None)
        batch: list[dict[str, Any]] = []
        max_bytes = 0
        total_bytes = 0
        oversized = 0
        document_count = 0

        target.drop()
        for match in source_matches.find({}, {"_id": 0}).sort("id", ASCENDING):
            match_id = match["id"]
            while current_group is not None and current_group[0] < match_id:
                current_group = next(delivery_groups, None)
            innings: dict[int, list[dict[str, Any]]] = {}
            if current_group is not None and current_group[0] == match_id:
                _, rows = current_group
                for row in rows:
                    innings.setdefault(row["inning"], []).append(row)
                current_group = next(delivery_groups, None)
            embedded = dict(match)
            embedded["innings"] = [
                {"inning": inning_no, "deliveries": balls}
                for inning_no, balls in sorted(innings.items())
            ]
            size = len(BSON.encode(embedded))
            max_bytes = max(max_bytes, size)
            total_bytes += size
            oversized += int(size >= MAX_BSON_BYTES)
            batch.append(embedded)
            document_count += 1
            if len(batch) >= 100:
                target.insert_many(batch, ordered=False)
                batch = []
        if batch:
            target.insert_many(batch, ordered=False)
        target.create_index([("id", ASCENDING)], name="idx_embedded_match_id")
        target.create_index([("season", ASCENDING)], name="idx_embedded_season")
        return {
            "documents": target.count_documents({}),
            "max_bson_bytes": max_bytes,
            "average_bson_bytes": total_bytes // max(document_count, 1),
            "oversized_documents": oversized,
        }
    finally:
        client.close()


def compare_queries() -> list[dict[str, Any]]:
    """Time comparable match-level and season-level reads in both designs."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        database = client[DB_NAME]
        normalized = database[DELIVERIES_COLLECTION]
        embedded = database[EMBEDDED_COLLECTION]
        if embedded.count_documents({}) == 0:
            raise RuntimeError("Run `python -m scripts.embedded_design --build` first.")

        results: list[dict[str, Any]] = []
        start = time.perf_counter()
        design_a_deliveries = list(normalized.find({"match_id": SAMPLE_MATCH_ID}, {"_id": 0}))
        design_a_ms = round((time.perf_counter() - start) * 1000, 3)
        start = time.perf_counter()
        match_doc = embedded.find_one({"id": SAMPLE_MATCH_ID}, {"_id": 0})
        design_b_deliveries = [ball for innings in match_doc["innings"] for ball in innings["deliveries"]]
        design_b_ms = round((time.perf_counter() - start) * 1000, 3)
        results.extend([
            {"query": "one match deliveries", "design": "A: referenced", "milliseconds": design_a_ms, "deliveries": len(design_a_deliveries)},
            {"query": "one match deliveries", "design": "B: embedded", "milliseconds": design_b_ms, "deliveries": len(design_b_deliveries)},
        ])

        season_pipeline_a = [{"$match": {"season": 2024}}, {"$group": {"_id": None, "runs": {"$sum": "$total_runs"}}}]
        season_pipeline_b = [
            {"$match": {"season": 2024}}, {"$unwind": "$innings"}, {"$unwind": "$innings.deliveries"},
            {"$group": {"_id": None, "runs": {"$sum": "$innings.deliveries.total_runs"}}},
        ]
        start = time.perf_counter()
        result_a = list(normalized.aggregate(season_pipeline_a, allowDiskUse=True))
        time_a = round((time.perf_counter() - start) * 1000, 3)
        start = time.perf_counter()
        result_b = list(embedded.aggregate(season_pipeline_b, allowDiskUse=True))
        time_b = round((time.perf_counter() - start) * 1000, 3)
        results.extend([
            {"query": "season 2024 total runs", "design": "A: referenced", "milliseconds": time_a, "runs": result_a[0]["runs"] if result_a else 0},
            {"query": "season 2024 total runs", "design": "B: embedded", "milliseconds": time_b, "runs": result_b[0]["runs"] if result_b else 0},
        ])
        return results
    finally:
        client.close()


def install_validator_and_demo_rejection() -> bool:
    """Install a $jsonSchema validator and prove it rejects an invalid match."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        database = client[DB_NAME]
        database.command({
            "collMod": MATCHES_COLLECTION,
            "validator": {"$jsonSchema": {
                "bsonType": "object",
                "required": ["id", "season", "date", "team1", "team2"],
                "properties": {
                    "id": {"bsonType": "int", "description": "source match identifier"},
                    "season": {"bsonType": "int", "description": "normalized season year"},
                    "date": {"bsonType": "date"},
                    "team1": {"bsonType": "string"},
                    "team2": {"bsonType": "string"},
                },
            }},
            "validationLevel": "strict",
            "validationAction": "error",
        })
        invalid_id = -999_999_002
        try:
            database[MATCHES_COLLECTION].insert_one({
                "id": invalid_id, "season": 2026, "date": "not a BSON date",
                "team1": 123, "team2": "Mumbai Indians",
            })
        except OperationFailure as exc:
            if exc.code != 121:
                raise
            print("Validator rejected the intentionally invalid match document (code 121).")
            return True
        finally:
            database[MATCHES_COLLECTION].delete_one({"id": invalid_id})
        return False
    finally:
        client.close()


def text_search(search_text: str = "Wankhede") -> list[dict[str, Any]]:
    """Create a text index and run a sample player/venue text search."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        matches = client[DB_NAME][MATCHES_COLLECTION]
        matches.create_index([("player_of_match", "text"), ("venue", "text")], name="idx_text_player_venue")
        return list(matches.find({"$text": {"$search": search_text}}, {"_id": 0, "id": 1, "season": 1, "venue": 1, "player_of_match": 1}).limit(5))
    finally:
        client.close()


def main() -> None:
    """Build requested extras and show verification summaries."""
    connected, message = check_connection()
    if not connected:
        print(message)
        raise SystemExit(1)
    print(message)
    try:
        print("Embedded collection stats:", build_embedded_collection())
        print("Design A/B comparisons:")
        for row in compare_queries():
            print(row)
        if not install_validator_and_demo_rejection():
            raise RuntimeError("The MongoDB validator did not reject the intentionally invalid document.")
        print("Text search sample:", text_search())
    except Exception as exc:
        print(f"Schema comparison could not be completed: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
