import numpy as np
import pandas as pd

# --- scoring ---
GOAL_POINTS = {"GK": 9, "DEF": 7, "MID": 6, "FWD": 5}
CS_POINTS = {"GK": 5, "DEF": 5, "MID": 1, "FWD": 0}

APPEARANCE_POINTS = 2
ASSIST_POINTS = 3
YELLOW_CARD_POINTS = -1
RED_CARD_POINTS = -2


def expected_points(player, fixture):
    """Expected fantasy points for one player in one fixture."""
    is_home = player["team"] == fixture["home_team"]

    team_xg = (
        fixture["home_expected_goals"]
        if is_home
        else fixture["away_expected_goals"]
    )

    cs_prob = (
        fixture["home_clean_sheet_probability"]
        if is_home
        else fixture["away_clean_sheet_probability"]
    )

    pos = player["position_fifa"]

    # Positive EV
    if player["goals"] > 5:
        goal_ev = (
            team_xg
            * player.get("goal_share", 0)
            * GOAL_POINTS.get(pos, 0)
        )
    else:
        goal_ev = 0
        
    assist_ev = (
        team_xg
        * min(player.get("assist_share", 0), .25)
        * ASSIST_POINTS
    )

    clean_sheet_ev = (
        cs_prob
        * CS_POINTS.get(pos, 0)
    )

    appearance_ev = APPEARANCE_POINTS

    # Deductions (expected)
    yellow_ev = (
        player.get("avg_club_yellow_cards_per_match", 0)
        * YELLOW_CARD_POINTS
    )

    red_ev = (
        player.get("avg_club_red_cards_per_match", 0)
        * RED_CARD_POINTS
    )
    
    ev = (appearance_ev
            + goal_ev
            + assist_ev
            + clean_sheet_ev
            + yellow_ev
            + red_ev)

    if (ev > 4) and (player["percent_selected"] < 5):
        ev = ev + 2

    # Testing this to see if it filters out players who won't see the light of day
    if (player["caps"] < 10):
        ev = 0

    return (
        ev
    )


def calculate_expected_points(players, fixtures):
    """Calculate expected points per gameday and total."""
    fixtures = fixtures.copy()
    fixtures["matchday"] = (
        fixtures["round"]
        .str.extract(r"(\d+)")
        .astype(int)
    )

    result = players[
        [
            "player_name_fifa",
            "team",
            "position_fifa",
            "price",
            "percent_selected",
            "caps",
            "goals"
        ]
    ].copy()

    for gd in [1, 2, 3]:
        gd_fixtures = fixtures[fixtures["matchday"] == gd]

        result[f"gd{gd}_points"] = players.apply(
            lambda p: sum(
                expected_points(p, f)
                for _, f in gd_fixtures.iterrows()
                if p["team"] in {f["home_team"], f["away_team"]}
            ),
            axis=1,
        )

    result["total_points"] = result[
        ["gd1_points", "gd2_points", "gd3_points"]
    ].sum(axis=1)

    return result.round(2)
