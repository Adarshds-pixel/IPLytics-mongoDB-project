"""Demonstrate MongoDB create, read, update, and delete operations."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

from pymongo import MongoClient

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
from scripts.config import (  # noqa: E402
    DB_NAME, MATCHES_COLLECTION, MONGO_URI, check_connection,
)


def main() -> None:
    """Run a self-cleaning CRUD demonstration against a temporary match."""
    connected, message = check_connection()
    if not connected:
        print(message)
        raise SystemExit(1)
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    collection = client[DB_NAME][MATCHES_COLLECTION]
    demo_id = -999_999_001
    try:
        collection.delete_one({"id": demo_id})
        sample = {
            "id": demo_id,
            "season": 2026,
            "season_raw": "CRUD demo",
            "date": datetime(2026, 1, 1),
            "venue": "Demo Ground",
            "team1": "Chennai Super Kings",
            "team2": "Mumbai Indians",
            "toss_winner": "Chennai Super Kings",
            "toss_decision": "bat",
            "winner": "Chennai Super Kings",
            "result": "runs",
            "result_margin": 10,
            "demo_record": True,
        }

        print("CREATE — insert a clearly marked temporary match")
        collection.insert_one(sample)
        print(collection.find_one({"id": demo_id}, {"_id": 0}))

        print("\nREAD — filter, project fields, and sort by date")
        results = list(
            collection.find({"demo_record": True}, {"_id": 0, "id": 1, "season": 1, "winner": 1})
            .sort("date", -1)
            .limit(5)
        )
        print(results)

        print("\nUPDATE ONE — add a review note to the demo match")
        one_result = collection.update_one({"id": demo_id}, {"$set": {"review_note": "updated by CRUD demo"}})
        print(f"Matched {one_result.matched_count}; modified {one_result.modified_count}.")
        print(collection.find_one({"id": demo_id}, {"_id": 0, "id": 1, "review_note": 1}))

        print("\nUPDATE MANY — flag demo records for cleanup")
        many_result = collection.update_many({"demo_record": True}, {"$set": {"cleanup_ready": True}})
        print(f"Matched {many_result.matched_count}; modified {many_result.modified_count}.")

        print("\nDELETE — remove all temporary demo records")
        delete_result = collection.delete_many({"demo_record": True})
        print(f"Deleted {delete_result.deleted_count}; remaining: {collection.count_documents({'id': demo_id})}.")
    finally:
        collection.delete_many({"demo_record": True})
        client.close()


if __name__ == "__main__":
    main()
