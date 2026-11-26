"""Compare aggregation explain statistics before and after project indexes."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Any

from pymongo import MongoClient

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
from scripts.config import (  # noqa: E402
    DB_NAME, DELIVERIES_COLLECTION, MONGO_URI, DOCS_DIR, check_connection,
)
from scripts.indexes import DELIVERY_INDEXES, create_indexes  # noqa: E402

BENCHMARK_FILE = DOCS_DIR / "benchmark_results.csv"
SAMPLE_MATCH_ID = 335982


def benchmark_cases() -> list[tuple[str, list[dict[str, Any]]]]:
    """Return identical selective queries that can use the requested indexes."""
    return [
        ("batter filter", [{"$match": {"batter": "V Kohli"}}, {"$group": {"_id": "$match_id", "runs": {"$sum": "$batsman_runs"}}}]),
        ("bowler filter", [{"$match": {"bowler": "SL Malinga"}}, {"$group": {"_id": "$match_id", "wickets": {"$sum": "$is_wicket"}}}]),
        ("season and batter", [{"$match": {"season": 2024, "batter": "V Kohli"}}, {"$group": {"_id": "$match_id", "runs": {"$sum": "$batsman_runs"}}}]),
        ("match innings over", [{"$match": {"match_id": SAMPLE_MATCH_ID, "inning": 1, "over": 0}}, {"$project": {"_id": 0, "batter": 1, "bowler": 1, "total_runs": 1}}]),
    ]


def collect_stage_names(node: Any) -> list[str]:
    """Walk nested explain output and collect execution stage names."""
    found: list[str] = []
    if isinstance(node, dict):
        stage = node.get("stage")
        if isinstance(stage, str):
            found.append(stage)
        for value in node.values():
            found.extend(collect_stage_names(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(collect_stage_names(value))
    return found


def explain_aggregate(collection, pipeline: list[dict[str, Any]]) -> dict[str, Any]:
    """Ask MongoDB for execution statistics for one aggregation pipeline."""
    command = {"aggregate": collection.name, "pipeline": pipeline, "cursor": {}, "allowDiskUse": True}
    explain = collection.database.command("explain", command, verbosity="executionStats")
    stats = explain.get("executionStats", {})
    stages = collect_stage_names(explain.get("queryPlanner", {})) + collect_stage_names(explain.get("executionStats", {}))
    if not stages:
        stages = collect_stage_names(explain.get("stages", []))
    access = "IXSCAN" if "IXSCAN" in stages else "COLLSCAN" if "COLLSCAN" in stages else ",".join(sorted(set(stages))) or "AGGREGATE"
    return {
        "stage": access,
        "totalDocsExamined": stats.get("totalDocsExamined", 0),
        "nReturned": stats.get("nReturned", 0),
        "executionTimeMillis": stats.get("executionTimeMillis", 0),
        "totalKeysExamined": stats.get("totalKeysExamined", 0),
    }


def explain_covered_find(collection) -> dict[str, Any]:
    """Explain a projection covered by the (season, batter) compound index."""
    return collection.find(
        {"season": 2024, "batter": "V Kohli"},
        {"_id": 0, "season": 1, "batter": 1},
    ).explain()


def covered_find_stats(collection) -> dict[str, Any]:
    """Normalize execution stats for the index-only projection example."""
    explain = explain_covered_find(collection)
    stats = explain.get("executionStats", {})
    stages = collect_stage_names(explain.get("queryPlanner", {})) + collect_stage_names(explain.get("executionStats", {}))
    return {
        "stage": "IXSCAN" if "IXSCAN" in stages else "COLLSCAN" if "COLLSCAN" in stages else ",".join(sorted(set(stages))) or "FIND",
        "totalDocsExamined": stats.get("totalDocsExamined", 0),
        "nReturned": stats.get("nReturned", 0),
        "executionTimeMillis": stats.get("executionTimeMillis", 0),
        "totalKeysExamined": stats.get("totalKeysExamined", 0),
    }


def drop_project_indexes(collection) -> None:
    """Drop only the known project index names for a clean no-index baseline."""
    owned_names = {name for _, name in DELIVERY_INDEXES}
    for name in list(collection.index_information()):
        if name in owned_names:
            collection.drop_index(name)


def benchmark(big: bool = False) -> list[dict[str, Any]]:
    """Run before/after explain comparisons and save a CSV report."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        database = client[DB_NAME]
        collection_name = "deliveries_big" if big else DELIVERIES_COLLECTION
        collection = database[collection_name]
        if collection.estimated_document_count() == 0:
            raise RuntimeError(f"{DB_NAME}.{collection_name} is empty. Import data first.")
        if big:
            # Remove only project-owned indexes so this is a true no-index baseline.
            drop_project_indexes(collection)
        else:
            drop_project_indexes(collection)
        results: list[dict[str, Any]] = []
        for label, pipeline in benchmark_cases():
            before = explain_aggregate(collection, pipeline)
            results.append({"dataset": "synthetic 10x" if big else "real CSV", "query": label, "index_state": "before", **before})
        covered_before = covered_find_stats(collection)
        results.append({"dataset": "synthetic 10x" if big else "real CSV", "query": "covered projection", "index_state": "before", **covered_before})
        if not big:
            create_indexes()
        else:
            for keys, name in DELIVERY_INDEXES:
                collection.create_index(keys, name=name)
        for label, pipeline in benchmark_cases():
            after = explain_aggregate(collection, pipeline)
            results.append({"dataset": "synthetic 10x" if big else "real CSV", "query": label, "index_state": "after", **after})
        covered_after = covered_find_stats(collection)
        results.append({"dataset": "synthetic 10x" if big else "real CSV", "query": "covered projection", "index_state": "after", **covered_after})
        return results
    finally:
        client.close()


def build_big_collection(replicas: int = 10, batch_size: int = 50_000) -> int:
    """Create deliveries_big by replicating deliveries with unique match ids."""
    if replicas < 1:
        raise ValueError("replicas must be at least 1")
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    try:
        database = client[DB_NAME]
        source = database[DELIVERIES_COLLECTION]
        target = database["deliveries_big"]
        source_count = source.count_documents({})
        if source_count == 0:
            raise RuntimeError(f"{DB_NAME}.{DELIVERIES_COLLECTION} is empty. Import data first.")
        max_match_id = source.find_one(sort=[("match_id", -1)])["match_id"]
        target.drop()
        total = 0
        for replica in range(replicas):
            shift = (max_match_id + 1) * replica
            batch: list[dict[str, Any]] = []
            for original in source.find({}, {"_id": 0}).batch_size(batch_size):
                copy = dict(original)
                copy["match_id"] += shift
                batch.append(copy)
                if len(batch) >= batch_size:
                    target.insert_many(batch, ordered=False)
                    total += len(batch)
                    print(f"Synthetic scale test: {total:,}/{source_count * replicas:,} documents inserted")
                    batch = []
            if batch:
                target.insert_many(batch, ordered=False)
                total += len(batch)
                print(f"Synthetic scale test: {total:,}/{source_count * replicas:,} documents inserted")
        if target.count_documents({}) != source_count * replicas:
            raise RuntimeError("Synthetic collection count does not match the requested replica count.")
        return total
    finally:
        client.close()


def write_results(rows: list[dict[str, Any]], append: bool = False) -> None:
    """Append benchmark rows while keeping one stable CSV header."""
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    fields = ["dataset", "query", "index_state", "stage", "totalDocsExamined", "totalKeysExamined", "nReturned", "executionTimeMillis"]
    write_mode = "a" if append and BENCHMARK_FILE.exists() else "w"
    with BENCHMARK_FILE.open(write_mode, newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        if write_mode == "w":
            writer.writeheader()
        writer.writerows(rows)


def print_comparison(rows: list[dict[str, Any]]) -> None:
    """Print a compact side-by-side comparison for terminal demos."""
    print(f"{'Dataset':<16} {'Query':<24} {'State':<7} {'Stage':<10} {'Docs':>10} {'Keys':>10} {'Returned':>9} {'Time ms':>8}")
    for row in rows:
        print(f"{row['dataset']:<16} {row['query']:<24} {row['index_state']:<7} {row['stage']:<10} "
              f"{row['totalDocsExamined']:>10} {row['totalKeysExamined']:>10} {row['nReturned']:>9} {row['executionTimeMillis']:>8}")


def main() -> None:
    """Run real-data benchmarking and optionally create a 10x synthetic set."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-big", action="store_true", help="also build and benchmark deliveries_big at --replicas scale")
    parser.add_argument("--benchmark-big", action="store_true", help="benchmark an existing deliveries_big collection without rebuilding it")
    parser.add_argument("--replicas", type=int, default=10, help="replica count for the synthetic scale test (default: 10)")
    args = parser.parse_args()
    connected, message = check_connection()
    if not connected:
        print(message)
        raise SystemExit(1)
    print(message)
    try:
        if args.build_big and args.benchmark_big:
            raise ValueError("Choose either --build-big or --benchmark-big, not both.")
        results = [] if args.benchmark_big else benchmark()
        if args.build_big:
            total = build_big_collection(args.replicas)
            print(f"Built synthetic scale test collection with {total:,} delivery documents.")
        if args.build_big or args.benchmark_big:
            if args.benchmark_big:
                print("Using the existing synthetic scale test collection.")
            results.extend(benchmark(big=True))
        write_results(results, append=args.benchmark_big)
        print_comparison(results)
        print(f"Saved results to {BENCHMARK_FILE}")
    except Exception as exc:
        print(f"Benchmark could not be completed: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
