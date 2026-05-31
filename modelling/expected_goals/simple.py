import pandas as pd
import numpy as np


MU = 1.33
BETA = 0.0017

def expected_goals(home_rating, away_rating,
                   mu=MU, beta=BETA):
    elo_diff = home_rating - away_rating

    home_xg = mu * np.exp(beta * elo_diff)
    away_xg = mu * np.exp(-beta * elo_diff)

    return home_xg, away_xg


def create_group_stage_predictions(
    teams_csv_path,
    matches_csv_path,
    mu=MU,
    beta=BETA
):
    # Load data
    teams = pd.read_csv(teams_csv_path)
    matches = pd.read_csv(matches_csv_path)

    # Keep only group stage matches
    group_matches = matches[matches["stage_id"] == 1].copy()

    # Join ratings/team names
    team_lookup = teams[
        ["id", "team_name", "rating", "fifa_code"]
    ].rename(columns={
        "id": "team_id"
    })

    group_matches = group_matches.merge(
        team_lookup.add_prefix("home_"),
        left_on="home_team_id",
        right_on="home_team_id",
        how="left"
    )

    group_matches = group_matches.merge(
        team_lookup.add_prefix("away_"),
        left_on="away_team_id",
        right_on="away_team_id",
        how="left"
    )

    # Compute expected goals
    home_xg = []
    away_xg = []

    for _, row in group_matches.iterrows():
        hxg, axg = expected_goals(
            row["home_rating"],
            row["away_rating"],
            mu=mu,
            beta=beta
        )

        home_xg.append(hxg)
        away_xg.append(axg)

    group_matches["home_expected_goals"] = home_xg
    group_matches["away_expected_goals"] = away_xg

    # Clean output
    result = group_matches[
        [
            "match_number",
            "kickoff_at",
            "match_label",
            "home_team_name",
            "away_team_name",
            "home_expected_goals",
            "away_expected_goals"
        ]
    ].copy()

    result["predicted_score"] = (
        result["home_expected_goals"].round(1).astype(str)
        + " - "
        + result["away_expected_goals"].round(1).astype(str)
    )

    return result

def calculate_group_stage_team_scores(
    teams_csv_path,
    matches_csv_path,
    mu=MU,
    beta=BETA
):
    # Load data
    teams = pd.read_csv(teams_csv_path)
    matches = pd.read_csv(matches_csv_path)

    # Keep only group stage matches
    group_matches = matches[
        matches["stage_id"] == 1
    ].copy()

    # Team lookup
    team_lookup = teams[
        ["id", "team_name", "group_letter", "rating"]
    ].rename(columns={"id": "team_id"})

    # Merge home teams
    group_matches = group_matches.merge(
        team_lookup.add_prefix("home_"),
        left_on="home_team_id",
        right_on="home_team_id",
        how="left"
    )

    # Merge away teams
    group_matches = group_matches.merge(
        team_lookup.add_prefix("away_"),
        left_on="away_team_id",
        right_on="away_team_id",
        how="left"
    )

    # Predict expected goals
    home_xg = []
    away_xg = []

    for _, row in group_matches.iterrows():
        hxg, axg = expected_goals(
            row["home_rating"],
            row["away_rating"],
            mu,
            beta
        )

        home_xg.append(hxg)
        away_xg.append(axg)

    group_matches["home_xg"] = home_xg
    group_matches["away_xg"] = away_xg

    # Home team contributions
    home_stats = pd.DataFrame({
        "team_id": group_matches["home_team_id"],
        "team_name": group_matches["home_team_name"],
        "group": group_matches["home_group_letter"],
        "goals_for": group_matches["home_xg"],
        "goals_against": group_matches["away_xg"]
    })

    # Away team contributions
    away_stats = pd.DataFrame({
        "team_id": group_matches["away_team_id"],
        "team_name": group_matches["away_team_name"],
        "group": group_matches["away_group_letter"],
        "goals_for": group_matches["away_xg"],
        "goals_against": group_matches["home_xg"]
    })

    # Combine match contributions
    all_stats = pd.concat(
        [home_stats, away_stats],
        ignore_index=True
    )

    # Aggregate per team
    team_totals = (
        all_stats
        .groupby(
            ["team_id", "team_name", "group"],
            as_index=False
        )
        .agg({
            "goals_for": "sum",
            "goals_against": "sum"
        })
    )

    # Goal difference
    team_totals["goal_difference"] = (
        team_totals["goals_for"]
        - team_totals["goals_against"]
    )

    # Round nicely
    for col in [
        "goals_for",
        "goals_against",
        "goal_difference"
    ]:
        team_totals[col] = (
            team_totals[col].round(2)
        )

    # Sort within group
    team_totals = team_totals.sort_values(
        ["group", "goal_difference"],
        ascending=[True, False]
    )

    return team_totals


if __name__ == "__main__":
    predictions = create_group_stage_predictions(
        "teams.csv",
        "matches.csv"
    )

    print(predictions.to_string(index=False))
