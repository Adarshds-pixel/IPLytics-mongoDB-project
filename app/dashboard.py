"""Streamlit dashboard for exploring the MongoDB IPL Analytics Engine."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st
from pymongo import MongoClient

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from scripts import queries  # noqa: E402
from scripts.config import (  # noqa: E402
    DB_NAME, DATA_DIR, DELIVERIES_COLLECTION, DOCS_DIR, MATCHES_COLLECTION,
    MONGO_URI,
)

st.set_page_config(page_title="IPL Analytics Engine", page_icon="🏏", layout="wide")
st.title("🏏 IPL Analytics Engine")
st.caption("Ball-by-ball analysis powered by MongoDB aggregation pipelines")

PLOT_TEMPLATE = "plotly_white"


@st.cache_resource
def get_client() -> MongoClient:
    """Create one reusable MongoDB client for this dashboard session."""
    return MongoClient(MONGO_URI, serverSelectionTimeoutMS=2500)


@st.cache_data(ttl=300, show_spinner="Running MongoDB aggregation…")
def load_query(function_name: str, *args: Any) -> pd.DataFrame | tuple[pd.DataFrame, ...]:
    """Cache a query result so tab changes do not rerun identical pipelines."""
    function = getattr(queries, function_name)
    return function(*args)


@st.cache_data(ttl=300)
def load_match_counts(start_season: int, end_season: int) -> pd.DataFrame:
    """Count matches by season with an aggregation pipeline."""
    pipeline = [
        {"$match": {"season": {"$gte": start_season, "$lte": end_season}}},
        {"$group": {"_id": "$season", "matches": {"$sum": 1}}},
        {"$project": {"_id": 0, "season": "$_id", "matches": 1}},
        {"$sort": {"season": 1}},
    ]
    rows = list(get_client()[DB_NAME][MATCHES_COLLECTION].aggregate(pipeline))
    return pd.DataFrame(rows)


@st.cache_data(ttl=300)
def load_kpis(start_season: int, end_season: int) -> dict[str, int]:
    """Load KPI values from MongoDB rather than fixed display values."""
    db = get_client()[DB_NAME]
    match_filter = {"season": {"$gte": start_season, "$lte": end_season}}
    delivery_filter = dict(match_filter)
    team_pipeline = [
        {"$match": {"season": {"$gte": start_season, "$lte": end_season}}},
        {"$group": {"_id": "$batting_team"}}, {"$count": "teams"},
    ]
    team_result = list(db[DELIVERIES_COLLECTION].aggregate(team_pipeline))
    season_result = list(db[MATCHES_COLLECTION].aggregate([
        {"$match": match_filter}, {"$group": {"_id": "$season"}}, {"$count": "seasons"},
    ]))
    return {
        "matches": db[MATCHES_COLLECTION].count_documents(match_filter),
        "deliveries": db[DELIVERIES_COLLECTION].count_documents(delivery_filter),
        "seasons": season_result[0]["seasons"] if season_result else 0,
        "teams": team_result[0]["teams"] if team_result else 0,
    }


def pipeline_expander(title: str, pipeline: list[dict[str, Any]]) -> None:
    """Show the MongoDB pipeline used for the chart or table in a tab."""
    with st.expander(f"MongoDB pipeline: {title}"):
        st.json(pipeline, expanded=False)


def show_frame(frame: pd.DataFrame, message: str = "No rows match the current filters.") -> None:
    """Render a query result table or a friendly empty state."""
    if frame is None or frame.empty:
        st.info(message)
    else:
        st.dataframe(frame, width="stretch", hide_index=True)


def filtered(frame: pd.DataFrame, season_range: tuple[int, int], team: str | None = None, player: str | None = None) -> pd.DataFrame:
    """Apply the sidebar controls to query result frames that expose those fields."""
    result = frame.copy()
    if "season" in result.columns:
        result = result[result["season"].between(*season_range)]
    if team and team != "All teams":
        for column in ("team", "batting_team", "bowler_team"):
            if column in result.columns:
                result = result[result[column] == team]
                break
    if player and player != "All players":
        for column in ("player", "batter", "bowler"):
            if column in result.columns:
                result = result[result[column] == player]
                break
    return result


def main() -> None:
    """Render filters, dashboard tabs, cached query results, and pipelines."""
    client = get_client()
    try:
        client.admin.command("ping")
        db = client[DB_NAME]
        seasons = sorted(db[MATCHES_COLLECTION].distinct("season"))
        teams = sorted(db[DELIVERIES_COLLECTION].distinct("batting_team"))
        batters = sorted(db[DELIVERIES_COLLECTION].distinct("batter"))
        bowlers = sorted(db[DELIVERIES_COLLECTION].distinct("bowler"))
        players = sorted(set(batters) | set(bowlers))
        if not seasons:
            st.warning("No IPL data was found. Run `python -m scripts.import_data` first.")
            return
    except Exception as exc:
        st.error("MongoDB is not reachable. Start MongoDB Community Server and confirm MONGO_URI in .env.")
        st.caption(str(exc))
        return

    with st.sidebar:
        st.header("Filters")
        season_range = st.slider("Season range", min_value=int(min(seasons)), max_value=int(max(seasons)),
                                 value=(int(min(seasons)), int(max(seasons))) if min(seasons) != max(seasons) else (int(min(seasons)), int(max(seasons))))
        selected_team = st.selectbox("Team", ["All teams", *teams])
        selected_player = st.selectbox("Player", ["All players", *players])
        st.caption(f"Database: {DB_NAME}")

    selected_team_value = None if selected_team == "All teams" else selected_team
    selected_player_value = None if selected_player == "All players" else selected_player
    tabs = st.tabs(["Overview", "Batting", "Bowling", "Venues and Toss", "Matchup Explorer", "Team Analysis", "Performance", "Data Explorer"])

    with tabs[0]:
        st.subheader("Tournament overview")
        kpis = load_kpis(*season_range)
        columns = st.columns(4)
        for column, label, key in zip(columns, ("Matches", "Deliveries", "Seasons", "Teams"), ("matches", "deliveries", "seasons", "teams")):
            column.metric(label, f"{kpis[key]:,}")
        match_counts = load_match_counts(*season_range)
        pipeline_expander("matches per season", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$group": {"_id": "$season", "matches": {"$sum": 1}}},
            {"$project": {"_id": 0, "season": "$_id", "matches": 1}}, {"$sort": {"season": 1}},
        ])
        if not match_counts.empty:
            st.plotly_chart(px.bar(match_counts, x="season", y="matches", template=PLOT_TEMPLATE, title="Matches by season"), width="stretch")
        team_wins = load_query("team_wins_overall", 20 if selected_team_value else 10, *season_range)
        if selected_team_value:
            team_wins = team_wins[team_wins["team"] == selected_team_value]
        pipeline_expander("top teams by wins", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}, "winner": {"$ne": None}}},
            {"$group": {"_id": "$winner", "wins": {"$sum": 1}}},
            {"$sort": {"wins": -1}}, {"$limit": 10},
        ])
        if not team_wins.empty:
            st.plotly_chart(px.bar(team_wins, x="wins", y="team", orientation="h", template=PLOT_TEMPLATE, title="Top teams by match wins"), width="stretch")

    with tabs[1]:
        st.subheader("Batting")
        top_batters = load_query("all_time_top_batters", 1000 if selected_player_value else 10, *season_range)
        pipeline_expander("all-time run scorers", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$group": {"_id": "$batter", "runs": {"$sum": "$batsman_runs"}}},
            {"$sort": {"runs": -1}}, {"$limit": 10}, {"$project": {"_id": 0, "batter": "$_id", "runs": 1}},
        ])
        if selected_player_value:
            top_batters = top_batters[top_batters["batter"] == selected_player_value]
        if not top_batters.empty:
            st.plotly_chart(px.bar(top_batters, x="runs", y="batter", orientation="h", template=PLOT_TEMPLATE, title="Top run scorers"), width="stretch")
        profile_player = selected_player_value or "V Kohli"
        profile = filtered(load_query("player_profile", profile_player), season_range, player=profile_player)
        pipeline_expander("selected player's seasonal profile", [
            {"$match": {"$or": [{"batter": profile_player}, {"player_dismissed": profile_player}]}},
            {"$group": {"_id": {"season": "$season", "match_id": "$match_id"}, "runs": {"$sum": {"$cond": [{"$eq": ["$batter", profile_player]}, "$batsman_runs", 0]}}}},
            {"$sort": {"_id.season": 1}},
        ])
        if not profile.empty:
            st.plotly_chart(px.line(profile, x="season", y="runs", markers=True, template=PLOT_TEMPLATE, title=f"{profile_player}: runs by season"), width="stretch")
        scatter = load_query("batting_average_strike_rate", *season_range)
        scatter = filtered(scatter, season_range, player=selected_player_value)
        pipeline_expander("strike rate versus average", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$group": {"_id": {"match_id": "$match_id", "batter": "$batter"}, "runs": {"$sum": "$batsman_runs"}, "balls": {"$sum": 1}}},
            {"$group": {"_id": "$_id.batter", "runs": {"$sum": "$runs"}, "balls": {"$sum": "$balls"}}},
        ])
        if not scatter.empty:
            st.plotly_chart(px.scatter(scatter, x="strike_rate", y="average", size="runs", hover_name="batter", template=PLOT_TEMPLATE,
                                      title="Strike rate versus batting average"), width="stretch")
        else:
            st.info("No batter has enough balls in the selected season range for the comparison.")

    with tabs[2]:
        st.subheader("Bowling")
        top_bowlers = load_query("all_time_top_bowlers", 1000 if selected_player_value else 10, *season_range)
        pipeline_expander("all-time credited wickets", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$match": {"player_dismissed": {"$ne": None}, "dismissal_kind": {"$nin": queries.EXCLUDED_BOWLER_DISMISSALS}}},
            {"$group": {"_id": "$bowler", "wickets": {"$sum": 1}}}, {"$sort": {"wickets": -1}}, {"$limit": 10},
        ])
        if selected_player_value:
            top_bowlers = top_bowlers[top_bowlers["bowler"] == selected_player_value]
        if not top_bowlers.empty:
            st.plotly_chart(px.bar(top_bowlers, x="wickets", y="bowler", orientation="h", template=PLOT_TEMPLATE, title="Top wicket takers"), width="stretch")
        death = load_query("best_death_bowlers", 60, *season_range)
        pipeline_expander("death-over economy", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}, "over": {"$gte": 15, "$lte": 19}}},
            {"$group": {"_id": "$bowler", "legal_balls": {"$sum": {"$cond": ["$is_legal_ball", 1, 0]}}}},
            {"$match": {"legal_balls": {"$gte": 60}}}, {"$sort": {"legal_balls": -1}},
        ])
        show_frame(death[["bowler", "runs_conceded", "legal_balls", "economy"]] if not death.empty else death)

    with tabs[3]:
        st.subheader("Venues and toss")
        venues = load_query("venue_analysis", *season_range)
        pipeline_expander("first-innings venue averages", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$match": {"inning": 1}},
            {"$group": {"_id": "$match_id", "score": {"$sum": "$total_runs"}, "venue": {"$first": "$venue"}}},
            {"$group": {"_id": "$venue", "average_first_innings_score": {"$avg": "$score"}, "matches_played": {"$sum": 1}}},
        ])
        if not venues.empty:
            st.plotly_chart(px.bar(venues.head(20), x="average_first_innings_score", y="venue", orientation="h", template=PLOT_TEMPLATE,
                                  title="Average first-innings score by venue"), width="stretch")
        toss_by_decision, toss_overall = load_query("toss_impact", *season_range)
        pipeline_expander("toss decision and toss-winner results", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$match": {"winner": {"$ne": None}}},
            {"$group": {"_id": "$toss_decision", "matches": {"$sum": 1}, "wins": {"$sum": {"$cond": [{"$eq": ["$winner", "$toss_winner"]}, 1, 0]}}}},
        ])
        if not toss_by_decision.empty:
            st.plotly_chart(px.bar(toss_by_decision, x="toss_decision", y="win_rate_pct", template=PLOT_TEMPLATE, title="Toss-winner match win rate by decision"), width="stretch")
        show_frame(toss_overall)

    with tabs[4]:
        st.subheader("Matchup explorer")
        batters = sorted(db[DELIVERIES_COLLECTION].distinct("batter"))
        bowlers = sorted(db[DELIVERIES_COLLECTION].distinct("bowler"))
        left, right = st.columns(2)
        batter = left.selectbox("Batter", batters, key="matchup_batter") if batters else None
        bowler = right.selectbox("Bowler", bowlers, key="matchup_bowler") if bowlers else None
        if batter and bowler:
            summary = load_query("batter_bowler_matchup", batter, bowler, *season_range)
            pipeline_expander("batter versus bowler summary", [
                {"$match": {"batter": batter, "bowler": bowler, "season": {"$gte": season_range[0], "$lte": season_range[1]}}},
                {"$group": {"_id": None, "runs": {"$sum": "$batsman_runs"}, "balls": {"$sum": {"$cond": [{"$ne": ["$extras_type", "wides"]}, 1, 0]}}}},
            ])
            if summary.empty:
                st.info("No balls were found for this matchup.")
            else:
                row = summary.iloc[0]
                metrics = st.columns(4)
                for col, label, value in zip(metrics, ("Runs", "Balls", "Dismissals", "Strike rate"), (row.runs, row.balls, row.dismissals, round(row.strike_rate, 2))):
                    col.metric(label, value)
                outcomes = load_query("batter_bowler_outcomes", batter, bowler, *season_range)
                pipeline_expander("matchup ball outcomes", [
                    {"$match": {"batter": batter, "bowler": bowler, "season": {"$gte": season_range[0], "$lte": season_range[1]}}},
                    {"$group": {"_id": {"runs": "$total_runs", "extras_type": "$extras_type", "is_wicket": "$is_wicket"}, "balls": {"$sum": 1}}},
                ])
                show_frame(outcomes)

    with tabs[5]:
        st.subheader("Team analysis")
        chase = load_query("chasing_vs_defending_win_rate", *season_range)
        pipeline_expander("win rate when chasing or defending", [
            {"$match": {"inning": 2, "season": {"$gte": season_range[0], "$lte": season_range[1]}}}, {"$group": {"_id": "$match_id", "chasing_team": {"$first": "$batting_team"}}},
            {"$lookup": {"from": MATCHES_COLLECTION, "localField": "_id", "foreignField": "id", "as": "match"}},
            {"$unwind": "$match"}, {"$group": {"_id": "$chasing_team", "matches": {"$sum": 1}}},
        ])
        if not chase.empty:
            st.plotly_chart(px.bar(chase, x="outcome", y="win_pct", template=PLOT_TEMPLATE, title="Win percentage by match role"), width="stretch")
        phase = filtered(load_query("phase_run_rate_by_team", *season_range), season_range, selected_team_value)
        pipeline_expander("team run rate by phase", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$addFields": {"phase": {"$switch": {"branches": [
                {"case": {"$lte": ["$over", 5]}, "then": "powerplay"},
                {"case": {"$lte": ["$over", 14]}, "then": "middle"},
            ], "default": "death"}}}},
            {"$group": {"_id": {"team": "$batting_team", "phase": "$phase"}, "runs": {"$sum": "$total_runs"},
                        "legal_balls": {"$sum": {"$cond": ["$is_legal_ball", 1, 0]}}}},
        ])
        if not phase.empty:
            phase_pivot = phase.pivot(index="team", columns="phase", values="run_rate").fillna(0)
            st.plotly_chart(px.imshow(phase_pivot, text_auto=".2f", aspect="auto", color_continuous_scale="Blues",
                                      template=PLOT_TEMPLATE, title="Run rate by team and innings phase"), width="stretch")

    with tabs[6]:
        st.subheader("Index performance")
        results_path = DOCS_DIR / "benchmark_results.csv"
        if results_path.exists():
            benchmark_data = pd.read_csv(results_path)
            if not benchmark_data.empty:
                selected_dataset = st.selectbox("Benchmark dataset", benchmark_data["dataset"].drop_duplicates().tolist())
                performance = benchmark_data[benchmark_data["dataset"] == selected_dataset]
                pipeline_expander("benchmark query sample", [{"$match": {"season": 2024, "batter": "V Kohli"}},
                                                               {"$group": {"_id": "$match_id", "runs": {"$sum": "$batsman_runs"}}}])
                st.plotly_chart(px.bar(performance, x="query", y="executionTimeMillis", color="index_state", barmode="group",
                                      template=PLOT_TEMPLATE, title="Explain execution time before and after indexes"), width="stretch")
                st.dataframe(performance, width="stretch", hide_index=True)
            else:
                st.info("No benchmark results have been recorded yet. Run `python -m scripts.benchmark`.")
        else:
            st.info("No benchmark results have been recorded yet. Run `python -m scripts.benchmark`.")

    with tabs[7]:
        st.subheader("Data explorer")
        examples = {
            "Season leaders": ("top_run_scorers_by_season", []),
            "Phase scoring": ("phase_run_rate_by_team", []),
            "Venue scores": ("venue_analysis", []),
            "Winner versus loser": ("winner_loser_runs_lookup", []),
        }
        selected_example = st.selectbox("Aggregation example", list(examples))
        name, args = examples[selected_example]
        sample_pipelines = {
            "Season leaders": [
                {"$group": {"_id": {"season": "$season", "player": "$batter"}, "runs": {"$sum": "$batsman_runs"}}},
                {"$sort": {"_id.season": 1, "runs": -1}},
                {"$group": {"_id": "$_id.season", "player": {"$first": "$_id.player"}, "runs": {"$first": "$runs"}}},
            ],
            "Phase scoring": [{"$group": {"_id": {"team": "$batting_team", "phase": "$phase"}, "runs": {"$sum": "$total_runs"}, "legal_balls": {"$sum": {"$cond": ["$is_legal_ball", 1, 0]}}}}],
            "Venue scores": [{"$match": {"inning": 1}}, {"$group": {"_id": "$match_id", "score": {"$sum": "$total_runs"}, "venue": {"$first": "$venue"}}}, {"$group": {"_id": "$venue", "average": {"$avg": "$score"}, "matches": {"$sum": 1}}}],
            "Winner versus loser": [{"$group": {"_id": {"match_id": "$match_id", "team": "$batting_team"}, "runs": {"$sum": "$total_runs"}}}, {"$lookup": {"from": MATCHES_COLLECTION, "localField": "_id.match_id", "foreignField": "id", "as": "match"}}],
        }
        pipeline_expander(selected_example, sample_pipelines[selected_example])
        result = load_query(name, *args)
        if isinstance(result, tuple):
            for frame in result:
                show_frame(frame)
        else:
            show_frame(result)


main()
