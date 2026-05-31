"""
world_cup_odds.py

Utilities for fetching and processing FPLJoe World Cup odds data.

Usage in notebook:

from world_cup_odds import (
    fetch_odds,
    extract_matches,
    aggregate_team_expected_goals
)

data = fetch_odds()
matches_df = extract_matches(data)
team_xg_df = aggregate_team_expected_goals(matches_df)

display(matches_df.head())
display(team_xg_df)
"""

from __future__ import annotations

from typing import Dict, Any, Optional
import requests
import pandas as pd


DEFAULT_URL = (
    "https://www.fpljoe.com/api/odds/overview"
    "?bookmaker=Sbobet&mode=world-cup"
)

def fetch_odds(
    url: str = DEFAULT_URL,
    timeout: int = 30,
) -> Dict[str, Any]:
    """
    Fetch World Cup odds data from FPLJoe API.

    Parameters
    ----------
    url : str
        API endpoint.
    timeout : int
        Request timeout in seconds.

    Returns
    -------
    dict
        Parsed JSON response.
    """
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()

    return response.json()


def infer_expected_result(
    lambda_home: float,
    lambda_away: float,
    draw_threshold: float = 0.15,
) -> str:
    """
    Infer expected result from expected goals.

    Parameters
    ----------
    lambda_home : float
        Home expected goals.
    lambda_away : float
        Away expected goals.
    draw_threshold : float
        Threshold where match is considered balanced enough to call a draw.

    Returns
    -------
    str
        'Home Win', 'Away Win', or 'Draw'
    """
    diff = lambda_home - lambda_away

    if abs(diff) <= draw_threshold:
        return "Draw"

    if diff > 0:
        return "Home Win"

    return "Away Win"


def extract_matches(data: dict) -> pd.DataFrame:
    """
    Extract fixture-level information into a DataFrame.

    Parameters
    ----------
    data : dict
        API response.

    Returns
    -------
    pd.DataFrame
    """
    fixtures = data.get("fixtures", [])

    rows = []

    for fixture in fixtures:
        rows.append(
            {
                "fixture_id": fixture.get("fixtureId"),
                "match_number": fixture.get("matchNumber"),
                "kickoff_utc": fixture.get("kickoffTsUtc"),
                "competition": fixture.get("competitionLabel"),
                "stage": fixture.get("stageKey"),
                "round": fixture.get("roundLabel"),
                "group": fixture.get("groupShortLabel"),
                "home_team": fixture.get("homeTeamName"),
                "away_team": fixture.get("awayTeamName"),
                "home_team_code": fixture.get("homeTeamCode"),
                "away_team_code": fixture.get("awayTeamCode"),
                "home_expected_goals": fixture.get("lambdaHome"),
                "away_expected_goals": fixture.get("lambdaAway"),
                "home_clean_sheet_probability": fixture.get("pHomeCs"),
                "away_clean_sheet_probability": fixture.get("pAwayCs"),
            }
        )

    df = pd.DataFrame(rows)

    if not df.empty:
        df["kickoff_utc"] = pd.to_datetime(
            df["kickoff_utc"],
            utc=True,
            errors="coerce",
        )

        # Ensure numerics are numeric and None -> NaN
        numeric_cols = [
            "home_expected_goals",
            "away_expected_goals",
            "home_clean_sheet_probability",
            "away_clean_sheet_probability",
        ]

        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def aggregate_team_expected_goals(
    matches_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Aggregate expected goals for each team across all fixtures.
    Missing xG values are ignored.
    """

    home_df = matches_df[
        ["home_team", "home_expected_goals"]
    ].rename(
        columns={
            "home_team": "team",
            "home_expected_goals": "expected_goals",
        }
    )

    away_df = matches_df[
        ["away_team", "away_expected_goals"]
    ].rename(
        columns={
            "away_team": "team",
            "away_expected_goals": "expected_goals",
        }
    )

    combined = pd.concat(
        [home_df, away_df],
        ignore_index=True,
    )

    # Drop missing expected goals
    combined = combined.dropna(subset=["expected_goals"])

    totals = (
        combined.groupby("team", as_index=False)[
            "expected_goals"
        ]
        .sum()
        .rename(
            columns={
                "expected_goals": "total_expected_goals"
            }
        )
        .sort_values(
            "total_expected_goals",
            ascending=False,
        )
        .reset_index(drop=True)
    )

    return totals




def get_world_cup_team_xg() -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Fetch API and return:
        1. fixture-level dataframe
        2. team aggregate xG dataframe
    """
    data = fetch_odds()
    matches_df = extract_matches(data)
    team_xg_df = aggregate_team_expected_goals(matches_df)

    return matches_df, team_xg_df



import pandas as pd

# FPL JOE'S DOESNT WORK FOR THE IVORY COAST
def apply_ivory_coast_fixture_overrides(
    matches_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Overwrite broken API fixture odds with manual values.
    Match identified by home + away team.
    """

    overrides = pd.DataFrame([
        {
            "home_team": "Ivory Coast",
            "away_team": "Ecuador",
            "home_expected_goals": 0.88,
            "away_expected_goals": 1.14,
            "home_clean_sheet_probability": 0.32,
            "away_clean_sheet_probability": 0.41,
        },
        {
            "home_team": "Germany",
            "away_team": "Ivory Coast",
            "home_expected_goals": 1.95,
            "away_expected_goals": 0.87,
            "home_clean_sheet_probability": 0.42,
            "away_clean_sheet_probability": 0.14,
        },
        {
            "home_team": "Curacao",
            "away_team": "Ivory Coast",
            "home_expected_goals": 0.67,
            "away_expected_goals": 2.19,
            "home_clean_sheet_probability": 0.11,
            "away_clean_sheet_probability": 0.51,
        },
    ])

    df = matches_df.copy()

    for _, row in overrides.iterrows():

        mask = (
            (df["home_team"] == row["home_team"])
            & (df["away_team"] == row["away_team"])
        )

        if mask.any():
            cols = [
                "home_expected_goals",
                "away_expected_goals",
                "home_clean_sheet_probability",
                "away_clean_sheet_probability",
            ]

            for col in cols:
                df.loc[mask, col] = row[col]

    return df

if __name__ == "__main__":
    matches, team_totals = get_world_cup_team_xg()

    print("\nMatches:")
    print(matches.head())

    print("\nTotal expected goals by team:")
    print(team_totals.head(20))
