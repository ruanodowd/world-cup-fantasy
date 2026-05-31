from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Iterable

import pandas as pd
from rapidfuzz import fuzz, process

from players.extract_fifa_players import players_json_to_dataframe


PROFILE_COLUMNS_TO_DROP = [
    "player_image_url",
    "outfitter",
    "player_agent_id",
    "player_agent_name",
    "contract_expires",
    "social_media_url",
    "contract_option",
    "date_of_last_contract_extension",
    "on_loan_from_club_id",
    "on_loan_from_club_name",
    "contract_there_expires",
    "second_club_url",
    "second_club_name",
    "third_club_url",
    "third_club_name",
    "fourth_club_url",
    "fourth_club_name",
]

FINAL_COLUMNS_TO_DROP = [
    "coach",
    "sort_name",
    "captain",
    "norm_name",
    "matched_master_name",
    "matched_slug",
    "match_score",
]


# ==========================================================
# Loading
# ==========================================================

def load_csv(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path)


def load_fifa_players_json(path: str | Path) -> pd.DataFrame:
    with open(path, "r", encoding="utf-8") as f:
        players = json.load(f)

    return players_json_to_dataframe(players)


# ==========================================================
# Cleaning
# ==========================================================

def clean_player_profiles(
    df: pd.DataFrame,
    columns_to_drop: Iterable[str] = PROFILE_COLUMNS_TO_DROP,
) -> pd.DataFrame:
    df = df.copy()

    cols = [c for c in columns_to_drop if c in df.columns]

    return df.drop(columns=cols)


def normalize_name(name: str) -> str:
    """
    Normalize player names/slugs for matching.
    """

    if pd.isna(name):
        return ""

    name = str(name).lower()

    name = unicodedata.normalize("NFKD", name)
    name = "".join(
        c for c in name
        if not unicodedata.combining(c)
    )

    name = re.sub(r"[^a-z0-9\s]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    name = re.sub(r"\s", "-", name)

    return name


# ==========================================================
# Matching
# ==========================================================

def nationality_match(team: str, citizenship: str) -> bool:
    """
    Checks whether national team appears in citizenship.
    """

    if pd.isna(team) or pd.isna(citizenship):
        return False

    team = str(team).strip().lower()
    citizenship = str(citizenship).lower()

    return team in citizenship


def match_player_ids(
    players_df: pd.DataFrame,
    master_df: pd.DataFrame,
    threshold: int = 90,
) -> pd.DataFrame:
    """
    Match players to master player_id using:
    1. exact normalized name match
    2. fuzzy matching constrained by nationality
    """

    players = players_df.copy()
    master = master_df.copy()

    players["norm_name"] = (
        players["player_name"]
        .apply(normalize_name)
    )

    master["norm_name"] = (
        master["player_slug"]
        .apply(normalize_name)
    )

    exact_lookup = (
        master[
            ["norm_name", "player_id"]
        ]
        .drop_duplicates("norm_name")
        .set_index("norm_name")["player_id"]
    )

    players["player_id"] = (
        players["norm_name"]
        .map(exact_lookup)
    )

    metadata_cols = [
        "matched_master_name",
        "matched_slug",
        "match_score",
        "nationality_verified",
    ]

    for col in metadata_cols:
        players[col] = None

    exact_mask = players["player_id"].notna()

    for idx in players[exact_mask].index:
        pid = players.loc[idx, "player_id"]

        match_row = master.loc[
            master["player_id"] == pid
        ].iloc[0]

        nationality_ok = nationality_match(
            players.loc[idx, "team"],
            match_row["citizenship"],
        )

        players.loc[idx, metadata_cols] = [
            match_row["player_name"],
            match_row["player_slug"],
            100,
            nationality_ok,
        ]

    unmatched_mask = players["player_id"].isna()

    for idx, player_row in players.loc[
        unmatched_mask
    ].iterrows():

        player_name = player_row["norm_name"]
        team = player_row["team"]

        candidate_master = master[
            master["citizenship"].apply(
                lambda x: nationality_match(team, x)
            )
        ]

        if candidate_master.empty:
            candidate_master = master

        result = process.extractOne(
            player_name,
            candidate_master["norm_name"].tolist(),
            scorer=fuzz.token_sort_ratio,
        )

        if result is None:
            continue

        matched_name, score, _ = result

        if score < threshold:
            players.loc[idx, "match_score"] = score
            continue

        match_row = candidate_master.loc[
            candidate_master["norm_name"]
            == matched_name
        ].iloc[0]

        players.loc[idx, "player_id"] = (
            match_row["player_id"]
        )

        players.loc[idx, metadata_cols] = [
            match_row["player_name"],
            match_row["player_slug"],
            score,
            nationality_match(
                team,
                match_row["citizenship"]
            ),
        ]

    return players


# ==========================================================
# Performance stats
# ==========================================================

def season_after_2022(
    season_name: str,
) -> bool:
    """
    Supports:
    - '2025'
    - '22/23'
    """

    season = str(season_name)

    if season.isdigit():
        return int(season) > 2022

    if "/" in season:
        start_year = season.split("/")[0]

        if start_year.isdigit():
            return int(start_year) > 21

    return False


def filter_recent_seasons(
    performances_df: pd.DataFrame,
) -> pd.DataFrame:
    return performances_df[
        performances_df["season_name"]
        .apply(season_after_2022)
    ].copy()


def calculate_player_rates(
    players_df: pd.DataFrame,
    performances_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Calculate club performance rates.
    """

    valid_ids = (
        players_df["player_id"]
        .dropna()
        .astype(int)
        .unique()
    )

    perf = filter_recent_seasons(
        performances_df
    )

    perf = perf[
        perf["player_id"].isin(valid_ids)
    ].copy()

    grouped = (
        perf.groupby(
            "player_id",
            as_index=False,
        )
        .agg(
            {
                "nb_on_pitch": "sum",
                "goals": "sum",
                "assists": "sum",
                "yellow_cards": "sum",
                "second_yellow_cards": "sum",
                "direct_red_cards": "sum",
            }
        )
    )

    matches = (
        grouped["nb_on_pitch"]
        .replace(0, pd.NA)
    )

    grouped["avg_club_goals_per_match"] = (
        grouped["goals"] / matches
    )

    grouped["avg_club_assists_per_match"] = (
        grouped["assists"] / matches
    )

    grouped[
        "avg_club_yellow_cards_per_match"
    ] = (
        grouped["yellow_cards"]
        / matches
    )

    grouped["total_red_cards"] = (
        grouped["direct_red_cards"]
        + grouped[
            "second_yellow_cards"
        ]
    )

    grouped[
        "avg_club_red_cards_per_match"
    ] = (
        grouped["total_red_cards"]
        / matches
    )

    grouped[
        "club_matches_played"
    ] = grouped["nb_on_pitch"]

    rate_cols = [
        "avg_club_goals_per_match",
        "avg_club_assists_per_match",
        "avg_club_yellow_cards_per_match",
        "avg_club_red_cards_per_match",
    ]

    grouped[rate_cols] = (
        grouped[rate_cols]
        .fillna(0)
    )

    grouped = grouped[
        [
            "player_id",
            "club_matches_played",
            *rate_cols,
        ]
    ]

    result = players_df.merge(
        grouped,
        on="player_id",
        how="left",
    )

    result[rate_cols] = (
        result[rate_cols]
        .fillna(0)
    )

    result["club_matches_played"] = (
        result[
            "club_matches_played"
        ].fillna(0)
    )

    return result


# ==========================================================
# Feature engineering
# ==========================================================

def calculate_average_goals(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Combine club + national goals.
    """

    df = df.copy()

    df[
        "national_goals_per_game"
    ] = (
        df["goals"]
        / df["caps"]
    )

    mask = (
        (
            df[
                "avg_club_goals_per_match"
            ]
            <= 0
        )
        | (
            df[
                "national_goals_per_game"
            ]
            <= 0
        )
    )

    df.loc[
        mask,
        [
            "avg_club_goals_per_match",
            "national_goals_per_game",
        ],
    ] = 0

    df["avg_goals"] = df[
        [
            "avg_club_goals_per_match",
            "national_goals_per_game",
        ]
    ].mean(axis=1)

    drop_cols = [
        c
        for c in (
            [
                "avg_club_goals_per_match",
                "national_goals_per_game",
            ]
            + FINAL_COLUMNS_TO_DROP
        )
        if c in df.columns
    ]

    return df.drop(columns=drop_cols)


# ==========================================================
# Pipeline
# ==========================================================

def build_player_dataset(
    players_csv: str | Path,
    profiles_csv: str | Path,
    performances_csv: str | Path,
    fuzzy_threshold: int = 90,
) -> pd.DataFrame:
    """
    End-to-end player pipeline.
    """

    profiles = clean_player_profiles(
        load_csv(profiles_csv)
    )

    players = load_csv(players_csv)

    performances = load_csv(
        performances_csv
    )

    players = match_player_ids(
        players,
        profiles,
        threshold=fuzzy_threshold,
    )

    players = calculate_player_rates(
        players,
        performances,
    )

    players = calculate_average_goals(
        players
    )

    return players