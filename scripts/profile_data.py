"""Inspect the supplied IPL CSV files and save a reproducible data profile."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
from scripts.config import DATA_DIR, DOCS_DIR  # noqa: E402


def load_csv(name: str) -> pd.DataFrame:
    """Read a project CSV, with a clear message when it is missing."""
    path = DATA_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Required dataset not found: {path}. Put {name} in data/.")
    return pd.read_csv(path, low_memory=False)


def profile() -> str:
    """Return a Markdown report based on the current CSV contents."""
    matches = load_csv("matches.csv")
    deliveries = load_csv("deliveries.csv")
    sections: list[str] = [
        "# IPL dataset profile",
        "",
        "Generated from the local CSV files by `python -m scripts.profile_data`. "
        "All counts and ranges below are computed from those files.",
        "",
    ]
    for title, frame in (("Matches", matches), ("Deliveries", deliveries)):
        sections.extend([f"## {title}", "", f"Rows: **{len(frame):,}**  ",
                         f"Columns: **{len(frame.columns)}**", "", "### Columns and dtypes", "",
                         "| Column | CSV dtype | Nulls |", "|---|---:|---:|"])
        for col in frame.columns:
            sections.append(f"| `{col}` | `{frame[col].dtype}` | {int(frame[col].isna().sum()):,} |")
        sections.extend(["", "### CSV column names", "", ", ".join(f"`{c}`" for c in frame.columns), ""])

    sections.extend(["## Domain checks", ""])
    if "over" in deliveries:
        over = pd.to_numeric(deliveries["over"], errors="coerce")
        sections.append(f"- `over` min/max: **{over.min()} / {over.max()}**; null/unparseable: {int(over.isna().sum()):,}.")
    if "season" in matches:
        seasons = matches["season"].dropna().astype(str).drop_duplicates().tolist()
        sections.extend(["- Distinct `season` values (as stored):", "", ", ".join(f"`{s}`" for s in seasons), ""])
        if "date" in matches.columns:
            date_years = pd.to_datetime(matches["date"], errors="coerce").dt.year
            season_years = matches.assign(match_year=date_years).groupby("season", dropna=False)["match_year"].agg(["min", "max"]).reset_index()
            sections.extend(["- Match calendar years by source `season` label (used for the normalized MongoDB season key):", "",
                             "| Source season | Match year min | Match year max |", "|---|---:|---:|"])
            sections.extend(f"| {row['season']} | {row['min']} | {row['max']} |" for _, row in season_years.iterrows())
            sections.append("")
    team_cols = [c for c in ("batting_team", "bowling_team", "team1", "team2", "toss_winner", "winner") if c in deliveries.columns or c in matches.columns]
    team_values: set[str] = set()
    for col in team_cols:
        frame = deliveries if col in deliveries.columns else matches
        team_values.update(frame[col].dropna().astype(str).unique())
    sections.extend(["- Distinct team/franchise names across available team fields:", "", 
                     ", ".join(f"`{name}`" for name in sorted(team_values)), ""])
    if "venue" in matches:
        venues = sorted(matches["venue"].dropna().astype(str).unique())
        sections.extend([f"- Distinct non-null venues: **{len(venues):,}**", "",
                         ", ".join(f"`{v}`" for v in venues), ""])
    if {"batter", "ball"}.issubset(deliveries.columns):
        top = deliveries.groupby("batter", dropna=True)["ball"].count().nlargest(10)
        sections.extend(["### Top 10 batters by delivery records", "",
                         "Count is delivery rows attributed to the batter (a practical balls-faced proxy; wides are not removed at this profiling stage).", "",
                         "| Batter | Delivery rows |", "|---|---:|"])
        sections.extend(f"| {player} | {int(count):,} |" for player, count in top.items())
        sections.append("")
    sections.extend(["## Expected versus observed columns", "",
                     "The import and analysis scripts must use the observed names listed above. Any absent or differently named expected fields should be handled explicitly before import.", ""])
    return "\n".join(sections)


def main() -> None:
    try:
        report = profile()
    except FileNotFoundError as exc:
        print(f"Data profile could not be created: {exc}")
        raise SystemExit(1) from exc
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    output = DOCS_DIR / "data_profile.md"
    output.write_text(report, encoding="utf-8")
    print(report)
    print(f"\nSaved profile to {output}")


if __name__ == "__main__":
    main()
