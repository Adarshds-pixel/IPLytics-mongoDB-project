"""Create the query-supporting MongoDB indexes used by this project."""

from __future__ import annotations

import sys
from pathlib import Path

from pymongo import ASCENDING
from pymongo import MongoClient

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
from scripts.config import (  # noqa: E402
    DB_NAME, DELIVERIES_COLLECTION, MATCHES_COLLECTION, MONGO_URI, check_connection,
)

DELIVERY_INDEXES = [
    ([('batter', ASCENDING)], "idx_batter"),
    ([('bowler', ASCENDING)], "idx_bowler"),
    ([('season', ASCENDING), ('batter', ASCENDING)], "idx_season_batter"),
    ([('season', ASCENDING), ('bowler', ASCENDING)], "idx_season_bowler"),
    ([('match_id', ASCENDING), ('inning', ASCENDING), ('over', ASCENDING)], "idx_match_inning_over"),
]
MATCH_INDEXES = [
    ([('season', ASCENDING)], "idx_season"),
    ([('venue', ASCENDING)], "idx_venue"),
    ([("player_of_match", "text"), ("venue", "text")], "idx_text_player_venue"),
]


def create_indexes() -> dict[str, str]:
    """Create named indexes; MongoDB safely reuses them on repeat runs."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        database = client[DB_NAME]
        created: dict[str, str] = {}
        for collection_name, definitions in (
            (DELIVERIES_COLLECTION, DELIVERY_INDEXES),
            (MATCHES_COLLECTION, MATCH_INDEXES),
        ):
            collection = database[collection_name]
            for keys, name in definitions:
                created[name] = collection.create_index(keys, name=name)
        return created
    finally:
        client.close()


def main() -> None:
    """Create indexes and print their names."""
    connected, message = check_connection()
    if not connected:
        print(message)
        raise SystemExit(1)
    print(message)
    for name in create_indexes():
        print(f"Ready: {name}")


if __name__ == "__main__":
    main()
