"""Shared project settings and MongoDB connection helpers."""

from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pymongo import MongoClient

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
DOCS_DIR = ROOT_DIR / "docs"
load_dotenv(ROOT_DIR / ".env")

import os

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "IPLytics")
MATCHES_COLLECTION = "matches"
DELIVERIES_COLLECTION = "deliveries"

# Franchise aliases observed in the supplied CSV files.
TEAM_NAME_MAP: dict[str, str] = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiant": "Rising Pune Supergiants",
}


def check_connection() -> tuple[bool, str]:
    """Ping the configured MongoDB server and return a friendly status."""
    client: Any = None
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2500)
        client.admin.command("ping")
        return True, f"Connected to MongoDB at {MONGO_URI}."
    except Exception as exc:
        return False, (
            "MongoDB is not reachable. Start MongoDB Community Server and "
            f"check MONGO_URI in .env. Details: {exc}"
        )
    finally:
        if client is not None:
            client.close()
