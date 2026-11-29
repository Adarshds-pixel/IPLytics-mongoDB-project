"""Streamlit dashboard for exploring the MongoDB IPL Analytics Engine."""

from __future__ import annotations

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
    DB_NAME,
    DELIVERIES_COLLECTION,
    DOCS_DIR,
    MATCHES_COLLECTION,
    MONGO_URI,
)


st.set_page_config(
    page_title="IPL Analytics | IPLytics",
    page_icon=":material/sports_cricket:",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={"About": "IPLytics · Ball-by-ball insights powered by MongoDB."},
)

st.session_state.setdefault("selected_team", "All teams")
st.session_state.setdefault("selected_player", "All players")
st.session_state.setdefault("aggregation_example", "Season leaders")

PLOT_TEMPLATE = "plotly_white"
PLOT_CONFIG = {"displayModeBar": False, "responsive": True}
CHART_COLORS = ["#2563eb", "#06b6d4", "#14b8a6", "#f59e0b", "#8b5cf6"]


@st.cache_resource
def get_client() -> MongoClient:
    """Create a reusable MongoDB client."""
    return MongoClient(MONGO_URI, serverSelectionTimeoutMS=2500)


@st.cache_data(ttl=300, show_spinner="Loading IPL analysis…")
def load_query(function_name: str, *args: Any) -> pd.DataFrame | tuple[pd.DataFrame, ...]:
    """Cache query results briefly so navigating between sections feels instant."""
    return getattr(queries, function_name)(*args)


@st.cache_data(ttl=300)
def load_dimensions() -> dict[str, list[Any]]:
    """Load filter choices once per cache interval."""
    db = get_client()[DB_NAME]
    return {
        "seasons": sorted(db[MATCHES_COLLECTION].distinct("season")),
        "teams": sorted(db[DELIVERIES_COLLECTION].distinct("batting_team")),
        "batters": sorted(db[DELIVERIES_COLLECTION].distinct("batter")),
        "bowlers": sorted(db[DELIVERIES_COLLECTION].distinct("bowler")),
    }


@st.cache_data(ttl=300)
def load_match_counts(start_season: int, end_season: int) -> pd.DataFrame:
    pipeline = [
        {"$match": {"season": {"$gte": start_season, "$lte": end_season}}},
        {"$group": {"_id": "$season", "matches": {"$sum": 1}}},
        {"$project": {"_id": 0, "season": "$_id", "matches": 1}},
        {"$sort": {"season": 1}},
    ]
    return pd.DataFrame(list(get_client()[DB_NAME][MATCHES_COLLECTION].aggregate(pipeline)))


@st.cache_data(ttl=300)
def load_kpis(start_season: int, end_season: int) -> dict[str, int]:
    db = get_client()[DB_NAME]
    match_filter = {"season": {"$gte": start_season, "$lte": end_season}}
    team_pipeline = [
        {"$match": match_filter},
        {"$group": {"_id": "$batting_team"}},
        {"$count": "teams"},
    ]
    season_pipeline = [
        {"$match": match_filter},
        {"$group": {"_id": "$season"}},
        {"$count": "seasons"},
    ]
    teams = list(db[DELIVERIES_COLLECTION].aggregate(team_pipeline))
    seasons = list(db[MATCHES_COLLECTION].aggregate(season_pipeline))
    return {
        "matches": db[MATCHES_COLLECTION].count_documents(match_filter),
        "deliveries": db[DELIVERIES_COLLECTION].count_documents(match_filter),
        "seasons": seasons[0]["seasons"] if seasons else 0,
        "teams": teams[0]["teams"] if teams else 0,
    }


def pipeline_expander(title: str, pipeline: list[dict[str, Any]]) -> None:
    with st.expander(f":material/data_object: MongoDB pipeline · {title}"):
        st.json(pipeline, expanded=False)


def show_frame(frame: pd.DataFrame, message: str = "No rows match the current filters.") -> None:
    if frame is None or frame.empty:
        st.info(message, icon=":material/info:")
    else:
        st.dataframe(frame, width="stretch", hide_index=True)


def chart(figure: Any, *, height: int = 390) -> None:
    figure.update_layout(
        template=PLOT_TEMPLATE,
        colorway=CHART_COLORS,
        height=height,
        margin={"l": 12, "r": 12, "t": 56, "b": 12},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, system-ui, sans-serif", "size": 13, "color": "#334155"},
        title={"x": 0.02, "xanchor": "left", "font": {"size": 17}},
        hoverlabel={"bgcolor": "#0f172a", "font": {"color": "white"}},
    )
    figure.update_xaxes(showgrid=True, gridcolor="#e9eef5", zeroline=False)
    figure.update_yaxes(showgrid=False, zeroline=False)
    st.plotly_chart(figure, width="stretch", config=PLOT_CONFIG)


def section_heading(title: str, description: str) -> None:
    st.subheader(title)
    st.caption(description)


def filtered(frame: pd.DataFrame, season_range: tuple[int, int], team: str | None = None,
             player: str | None = None) -> pd.DataFrame:
    result = frame.copy()
    if "season" in result.columns:
        result = result[result["season"].between(*season_range)]
    if team:
        for column in ("team", "batting_team", "bowler_team"):
            if column in result.columns:
                result = result[result[column] == team]
                break
    if player:
        for column in ("player", "batter", "bowler"):
            if column in result.columns:
                result = result[result[column] == player]
                break
    return result


def render_sidebar(dimensions: dict[str, list[Any]]) -> tuple[tuple[int, int], str | None, str | None]:
    seasons = [int(season) for season in dimensions["seasons"]]
    teams = dimensions["teams"]
    players = sorted(set(dimensions["batters"]) | set(dimensions["bowlers"]))
    if st.session_state.get("season_range") not in [None, (min(seasons), max(seasons))] and (
        not isinstance(st.session_state.get("season_range"), tuple)
        or len(st.session_state["season_range"]) != 2
        or st.session_state["season_range"][0] < min(seasons)
        or st.session_state["season_range"][1] > max(seasons)
    ):
        st.session_state["season_range"] = (min(seasons), max(seasons))
    st.session_state.setdefault("season_range", (min(seasons), max(seasons)))
    if st.session_state["selected_team"] not in ["All teams", *teams]:
        st.session_state["selected_team"] = "All teams"
    if st.session_state["selected_player"] not in ["All players", *players]:
        st.session_state["selected_player"] = "All players"
    with st.sidebar:
        st.markdown("## :material/tune: Explore IPL")
        st.caption("Choose a season, team, or player to focus every relevant view.")
        st.divider()

        season_range = st.slider(
            "Season range",
            min_value=min(seasons),
            max_value=max(seasons),
            value=(min(seasons), max(seasons)),
            help="The selected seasons apply across the dashboard.",
            key="season_range",
        )
        selected_team = st.selectbox(
            "Team",
            ["All teams", *teams],
            help="Team selection narrows team comparisons where applicable.",
            key="selected_team",
        )
        selected_player = st.selectbox(
            "Player",
            ["All players", *players],
            help="Player selection focuses batting and bowling leaderboards.",
            key="selected_player",
        )
        st.divider()
        st.caption(f":material/database: **{DB_NAME}** · MongoDB")
        st.caption("Data refreshes automatically every 5 minutes.")

    return (
        season_range,
        None if selected_team == "All teams" else selected_team,
        None if selected_player == "All players" else selected_player,
    )


def render_overview(season_range: tuple[int, int], selected_team: str | None) -> None:
    section_heading("Tournament overview", "A quick read of match volume and team results in the selected seasons.")
    with st.container(border=True):
        kpis = load_kpis(*season_range)
        cols = st.columns(4)
        for col, label, key, icon in zip(
            cols,
            ("Matches", "Deliveries", "Seasons", "Teams"),
            ("matches", "deliveries", "seasons", "teams"),
            ("sports_cricket", "sports_baseball", "calendar_month", "groups"),
        ):
            col.metric(f":material/{icon}: {label}", f"{kpis[key]:,}")

    left, right = st.columns(2, gap="large")
    with left, st.container(border=True):
        st.markdown("#### Matches by season")
        counts = load_match_counts(*season_range)
        if counts.empty:
            st.info("No matches in this season range.")
        else:
            fig = px.bar(counts, x="season", y="matches", text_auto=True)
            fig.update_traces(marker_color=CHART_COLORS[0], textposition="outside")
            chart(fig, height=350)
        pipeline_expander("matches per season", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$group": {"_id": "$season", "matches": {"$sum": 1}}},
            {"$project": {"_id": 0, "season": "$_id", "matches": 1}},
            {"$sort": {"season": 1}},
        ])

    with right, st.container(border=True):
        st.markdown("#### Teams with the most wins")
        wins = load_query("team_wins_overall", 20 if selected_team else 10, *season_range)
        if selected_team and not wins.empty:
            wins = wins[wins["team"] == selected_team]
        if wins.empty:
            st.info("No team wins are available for this selection.")
        else:
            fig = px.bar(wins, x="wins", y="team", orientation="h", text="wins")
            fig.update_traces(marker_color=CHART_COLORS[1], textposition="outside")
            fig.update_layout(yaxis={"categoryorder": "total ascending"})
            chart(fig, height=350)
        pipeline_expander("top teams by wins", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}, "winner": {"$ne": None}}},
            {"$group": {"_id": "$winner", "wins": {"$sum": 1}}},
            {"$sort": {"wins": -1}}, {"$limit": 10},
        ])


def render_batting(season_range: tuple[int, int], selected_player: str | None) -> None:
    section_heading("Batting", "Compare run production, season-by-season output, and scoring efficiency.")
    top, tail = st.columns([1.2, 1], gap="large")
    with top, st.container(border=True):
        st.markdown("#### Leading run scorers")
        batters = load_query("all_time_top_batters", 1000 if selected_player else 10, *season_range)
        if selected_player and not batters.empty:
            batters = batters[batters["batter"] == selected_player]
        if batters.empty:
            st.info("No batting results for this selection.")
        else:
            fig = px.bar(batters, x="runs", y="batter", orientation="h", text="runs")
            fig.update_traces(marker_color=CHART_COLORS[0], textposition="outside")
            fig.update_layout(yaxis={"categoryorder": "total ascending"})
            chart(fig, height=420)
        pipeline_expander("all-time run scorers", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$group": {"_id": "$batter", "runs": {"$sum": "$batsman_runs"}}},
            {"$sort": {"runs": -1}}, {"$limit": 10},
            {"$project": {"_id": 0, "batter": "$_id", "runs": 1}},
        ])

    with tail, st.container(border=True):
        player = selected_player or "V Kohli"
        st.markdown(f"#### {player}: runs by season")
        profile = filtered(load_query("player_profile", player), season_range, player=player)
        if profile.empty:
            st.info("No profile data for this player in the selected seasons.")
        else:
            chart(px.line(profile, x="season", y="runs", markers=True), height=300)
        pipeline_expander("selected player's seasonal profile", [
            {"$match": {"$or": [{"batter": player}, {"player_dismissed": player}]}},
            {"$group": {"_id": {"season": "$season", "match_id": "$match_id"},
                        "runs": {"$sum": {"$cond": [{"$eq": ["$batter", player]}, "$batsman_runs", 0]}}}},
            {"$sort": {"_id.season": 1}},
        ])

    with st.container(border=True):
        st.markdown("#### Average and strike rate")
        scatter = filtered(load_query("batting_average_strike_rate", *season_range), season_range, player=selected_player)
        if scatter.empty:
            st.info("No batter has enough balls in this season range for the comparison.")
        else:
            chart(px.scatter(scatter, x="strike_rate", y="average", size="runs", hover_name="batter"), height=420)
        pipeline_expander("strike rate versus average", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$group": {"_id": {"match_id": "$match_id", "batter": "$batter"},
                        "runs": {"$sum": "$batsman_runs"}, "balls": {"$sum": 1}}},
            {"$group": {"_id": "$_id.batter", "runs": {"$sum": "$runs"}, "balls": {"$sum": "$balls"}}},
        ])


def render_bowling(season_range: tuple[int, int], selected_player: str | None) -> None:
    section_heading("Bowling", "Track credited wickets and economy in the high-pressure death overs.")
    left, right = st.columns([1, 1.2], gap="large")
    with left, st.container(border=True):
        st.markdown("#### Leading wicket takers")
        bowlers = load_query("all_time_top_bowlers", 1000 if selected_player else 10, *season_range)
        if selected_player and not bowlers.empty:
            bowlers = bowlers[bowlers["bowler"] == selected_player]
        if bowlers.empty:
            st.info("No bowling results for this selection.")
        else:
            fig = px.bar(bowlers, x="wickets", y="bowler", orientation="h", text="wickets")
            fig.update_traces(marker_color=CHART_COLORS[2], textposition="outside")
            fig.update_layout(yaxis={"categoryorder": "total ascending"})
            chart(fig, height=420)
        pipeline_expander("credited wickets", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$match": {"player_dismissed": {"$ne": None}, "dismissal_kind": {"$nin": queries.EXCLUDED_BOWLER_DISMISSALS}}},
            {"$group": {"_id": "$bowler", "wickets": {"$sum": 1}}},
            {"$sort": {"wickets": -1}}, {"$limit": 10},
        ])
    with right, st.container(border=True):
        st.markdown("#### Death-over economy")
        death = load_query("best_death_bowlers", 60, *season_range)
        if selected_player and not death.empty:
            death = death[death["bowler"] == selected_player]
        show_frame(death[["bowler", "runs_conceded", "legal_balls", "economy"]] if not death.empty else death,
                   "No bowlers meet the minimum legal-ball threshold in this selection.")
        pipeline_expander("death-over economy", [
            {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}, "over": {"$gte": 15, "$lte": 19}}},
            {"$group": {"_id": "$bowler", "legal_balls": {"$sum": {"$cond": ["$is_legal_ball", 1, 0]}}}},
            {"$match": {"legal_balls": {"$gte": 60}}}, {"$sort": {"legal_balls": -1}},
        ])


def render_team_venue(season_range: tuple[int, int], selected_team: str | None) -> None:
    section_heading("Teams, venues and toss", "Understand match roles, scoring phases, ground conditions, and toss decisions.")
    tab_team, tab_venue = st.tabs(["Team analysis", "Venues & toss"])
    with tab_team:
        a, b = st.columns(2, gap="large")
        with a, st.container(border=True):
            st.markdown("#### Chasing versus defending")
            chase = load_query("chasing_vs_defending_win_rate", *season_range)
            if chase.empty:
                st.info("No match-role data in this season range.")
            else:
                chart(px.bar(chase, x="outcome", y="win_pct", text_auto=".1f"), height=340)
            pipeline_expander("win rate by match role", [
                {"$match": {"inning": 2, "season": {"$gte": season_range[0], "$lte": season_range[1]}}},
                {"$group": {"_id": "$match_id", "chasing_team": {"$first": "$batting_team"}}},
                {"$lookup": {"from": MATCHES_COLLECTION, "localField": "_id", "foreignField": "id", "as": "match"}},
                {"$unwind": "$match"}, {"$group": {"_id": "$chasing_team", "matches": {"$sum": 1}}},
            ])
        with b, st.container(border=True):
            st.markdown("#### Run rate by innings phase")
            phase = filtered(load_query("phase_run_rate_by_team", *season_range), season_range, selected_team)
            if phase.empty:
                st.info("No phase scoring data for this selection.")
            else:
                pivot = phase.pivot(index="team", columns="phase", values="run_rate").fillna(0)
                chart(px.imshow(pivot, text_auto=".2f", aspect="auto", color_continuous_scale="Blues"), height=420)
            pipeline_expander("team run rate by phase", [
                {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
                {"$addFields": {"phase": {"$switch": {"branches": [
                    {"case": {"$lte": ["$over", 5]}, "then": "powerplay"},
                    {"case": {"$lte": ["$over", 14]}, "then": "middle"},
                ], "default": "death"}}}},
                {"$group": {"_id": {"team": "$batting_team", "phase": "$phase"}, "runs": {"$sum": "$total_runs"},
                            "legal_balls": {"$sum": {"$cond": ["$is_legal_ball", 1, 0]}}}},
            ])
    with tab_venue:
        c, d = st.columns([1.2, 1], gap="large")
        with c, st.container(border=True):
            st.markdown("#### First-innings scores by venue")
            venues = load_query("venue_analysis", *season_range)
            if venues.empty:
                st.info("No venue data in this season range.")
            else:
                chart(px.bar(venues.head(20), x="average_first_innings_score", y="venue", orientation="h"), height=470)
            pipeline_expander("first-innings venue averages", [
                {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]} }},
                {"$match": {"inning": 1}},
                {"$group": {"_id": "$match_id", "score": {"$sum": "$total_runs"}, "venue": {"$first": "$venue"}}},
                {"$group": {"_id": "$venue", "average_first_innings_score": {"$avg": "$score"}, "matches_played": {"$sum": 1}}},
            ])
        with d, st.container(border=True):
            st.markdown("#### Toss decision impact")
            by_decision, overall = load_query("toss_impact", *season_range)
            if by_decision.empty:
                st.info("No toss results in this season range.")
            else:
                chart(px.bar(by_decision, x="toss_decision", y="win_rate_pct", text_auto=".1f"), height=320)
            st.markdown("**Overall toss-winner results**")
            show_frame(overall)
            pipeline_expander("toss decision and toss-winner results", [
                {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
                {"$match": {"winner": {"$ne": None}}},
                {"$group": {"_id": "$toss_decision", "matches": {"$sum": 1},
                            "wins": {"$sum": {"$cond": [{"$eq": ["$winner", "$toss_winner"]}, 1, 0]}}}},
            ])


def render_matchup(season_range: tuple[int, int], dimensions: dict[str, list[Any]]) -> None:
    section_heading("Matchup explorer", "Select a batter and bowler to inspect their head-to-head record.")
    batters, bowlers = dimensions["batters"], dimensions["bowlers"]
    if batters:
        st.session_state.setdefault("matchup_batter", batters[0])
        if st.session_state["matchup_batter"] not in batters:
            st.session_state["matchup_batter"] = batters[0]
    if bowlers:
        st.session_state.setdefault("matchup_bowler", bowlers[0])
        if st.session_state["matchup_bowler"] not in bowlers:
            st.session_state["matchup_bowler"] = bowlers[0]
    with st.container(border=True):
        left, right = st.columns(2, gap="large")
        batter = left.selectbox("Batter", batters, key="matchup_batter", help="Type to search the batter list.") if batters else None
        bowler = right.selectbox("Bowler", bowlers, key="matchup_bowler", help="Type to search the bowler list.") if bowlers else None
    if not batter or not bowler:
        st.info("Choose a batter and bowler to see this matchup.")
        return

    summary = load_query("batter_bowler_matchup", batter, bowler, *season_range)
    with st.container(border=True):
        st.markdown(f"#### {batter} against {bowler}")
        pipeline_expander("batter versus bowler summary", [
            {"$match": {"batter": batter, "bowler": bowler, "season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$group": {"_id": None, "runs": {"$sum": "$batsman_runs"},
                        "balls": {"$sum": {"$cond": [{"$ne": ["$extras_type", "wides"]}, 1, 0]}}}},
        ])
        if summary.empty:
            st.info("No deliveries were found for this matchup in the selected seasons.")
            return
        row = summary.iloc[0]
        metrics = st.columns(4)
        for col, label, value in zip(metrics, ("Batter runs", "Balls faced", "Dismissals", "Strike rate"),
                                     (row.runs, row.balls, row.dismissals, round(row.strike_rate, 2))):
            col.metric(label, value)
    outcomes = load_query("batter_bowler_outcomes", batter, bowler, *season_range)
    with st.container(border=True):
        st.markdown("#### Delivery outcomes")
        st.caption("Each row counts deliveries with the same outcome. Total runs includes extras; Batter runs above excludes extras.")
        if not outcomes.empty:
            display_outcomes = outcomes.rename(columns={
                "runs": "Total runs",
                "balls": "Deliveries",
                "extras_type": "Extra type",
                "is_wicket": "Wicket",
            }).copy()
            display_outcomes["Wicket"] = display_outcomes["Wicket"].map(
                lambda value: "Yes" if str(value).strip().lower() in {"true", "1"} else "No"
            )
            display_outcomes = display_outcomes[["Total runs", "Extra type", "Wicket", "Deliveries"]]
            show_frame(display_outcomes)
        else:
            show_frame(outcomes)
        pipeline_expander("matchup ball outcomes", [
            {"$match": {"batter": batter, "bowler": bowler, "season": {"$gte": season_range[0], "$lte": season_range[1]}}},
            {"$group": {"_id": {"runs": "$total_runs", "extras_type": "$extras_type", "is_wicket": "$is_wicket"}, "balls": {"$sum": 1}}},
        ])


def render_data_performance(season_range: tuple[int, int]) -> None:
    section_heading("Data & performance", "Explore example aggregation results and inspect the project's index benchmarks.")
    data_tab, perf_tab = st.tabs(["Aggregation explorer", "Index performance"])
    with data_tab:
        examples = {
            "Season leaders": ("top_run_scorers_by_season", [*season_range]),
            "Phase scoring": ("phase_run_rate_by_team", [*season_range]),
            "Venue scores": ("venue_analysis", [*season_range]),
            "Winner versus loser": ("winner_loser_runs_lookup", [*season_range]),
        }
        selected = st.selectbox("Aggregation example", list(examples), key="aggregation_example")
        name, args = examples[selected]
        sample_pipelines = {
            "Season leaders": [
                {"$match": {"season": {"$gte": season_range[0], "$lte": season_range[1]}}},
                {"$group": {"_id": {"season": "$season", "player": "$batter"}, "runs": {"$sum": "$batsman_runs"}}},
                {"$sort": {"_id.season": 1, "runs": -1}},
                {"$group": {"_id": "$_id.season", "player": {"$first": "$_id.player"}, "runs": {"$first": "$runs"}}},
            ],
            "Phase scoring": [{"$group": {"_id": {"team": "$batting_team", "phase": "$phase"}, "runs": {"$sum": "$total_runs"}, "legal_balls": {"$sum": {"$cond": ["$is_legal_ball", 1, 0]}}}}],
            "Venue scores": [{"$match": {"inning": 1}}, {"$group": {"_id": "$match_id", "score": {"$sum": "$total_runs"}, "venue": {"$first": "$venue"}}}, {"$group": {"_id": "$venue", "average": {"$avg": "$score"}, "matches": {"$sum": 1}}}],
            "Winner versus loser": [
                {"$match": {"inning": {"$lte": 2}, "season": {"$gte": season_range[0], "$lte": season_range[1]}}},
                {"$group": {"_id": {"match_id": "$match_id", "team": "$batting_team"}, "runs": {"$sum": "$total_runs"}}},
                {"$lookup": {"from": MATCHES_COLLECTION, "localField": "_id.match_id", "foreignField": "id", "as": "match"}},
            ],
        }
        with st.container(border=True):
            pipeline_expander(selected, sample_pipelines[selected])
            result = load_query(name, *args)
            if isinstance(result, tuple):
                for frame in result:
                    show_frame(frame)
            else:
                show_frame(result)
    with perf_tab:
        results_path = DOCS_DIR / "benchmark_results.csv"
        if not results_path.exists():
            st.info("Benchmark results have not been recorded yet. Run the benchmark script to populate this view.")
            return
        data = pd.read_csv(results_path)
        if data.empty:
            st.info("Benchmark results have not been recorded yet. Run the benchmark script to populate this view.")
            return
        with st.container(border=True):
            datasets = data["dataset"].drop_duplicates().tolist()
            st.session_state.setdefault("benchmark_dataset", datasets[0])
            if st.session_state["benchmark_dataset"] not in datasets:
                st.session_state["benchmark_dataset"] = datasets[0]
            dataset = st.selectbox("Benchmark dataset", datasets, key="benchmark_dataset")
            performance = data[data["dataset"] == dataset]
            pipeline_expander("benchmark query sample", [
                {"$match": {"season": 2024, "batter": "V Kohli"}},
                {"$group": {"_id": "$match_id", "runs": {"$sum": "$batsman_runs"}}},
            ])
            chart(px.bar(performance, x="query", y="executionTimeMillis", color="index_state", barmode="group"), height=380)
            st.markdown("#### Benchmark details")
            st.dataframe(performance, width="stretch", hide_index=True)


def main() -> None:
    st.markdown("# IPL Analytics")
    st.caption("A clear view of every run, wicket, venue, and match result in the IPL dataset.")
    client = get_client()
    try:
        with st.status("Connecting to IPLytics…", expanded=False) as status:
            client.admin.command("ping")
            dimensions = load_dimensions()
            status.update(label="Connected to MongoDB", state="complete", expanded=False)
    except Exception as exc:
        st.error("MongoDB is unavailable. Start MongoDB Community Server and confirm MONGO_URI in .env.", icon=":material/database_off:")
        with st.expander("Connection details"):
            st.code(str(exc))
        return

    if not dimensions["seasons"]:
        st.warning("No IPL data was found. Import the supplied match and delivery data to get started.")
        return

    season_range, selected_team, selected_player = render_sidebar(dimensions)
    st.badge(f"{season_range[0]}–{season_range[1]} seasons", icon=":material/calendar_month:", color="blue")
    if selected_team:
        st.badge(selected_team, icon=":material/groups:", color="green")
    if selected_player:
        st.badge(selected_player, icon=":material/person:", color="violet")

    overview, batting, bowling, teams, matchup, data_perf = st.tabs([
        ":material/space_dashboard: Overview",
        ":material/sports_cricket: Batting",
        ":material/sports: Bowling",
        ":material/stadium: Teams & venues",
        ":material/swap_horiz: Matchups",
        ":material/query_stats: Data & performance",
    ])
    with overview:
        render_overview(season_range, selected_team)
    with batting:
        render_batting(season_range, selected_player)
    with bowling:
        render_bowling(season_range, selected_player)
    with teams:
        render_team_venue(season_range, selected_team)
    with matchup:
        render_matchup(season_range, dimensions)
    with data_perf:
        render_data_performance(season_range)


main()
