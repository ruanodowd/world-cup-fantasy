import pandas as pd
from pulp import (
    LpProblem,
    LpMaximize,
    LpVariable,
    lpSum,
    LpBinary,
    PULP_CBC_CMD,
    value,
)


DEFAULT_SQUAD_REQUIREMENTS = {
    "GK": 2,
    "DEF": 5,
    "MID": 5,
    "FWD": 3,
}

DEFAULT_TRANSFER_LIMITS = {
    2: 2,  # before MD2
    3: 2,  # before MD3
}


def optimise_multi_matchday(
    expected_points_df: pd.DataFrame,
    budget: float = 100,
    country_limit: int = 3,
    squad_requirements: dict | None = None,
    transfer_limits: dict | None = None,
    matchdays: list[int] | None = None,
) -> pd.DataFrame:
    """
    Optimise fantasy squad across multiple matchdays.

    Parameters
    ----------
    expected_points_df : pd.DataFrame
        Output of calculate_expected_points().

    budget : float
        Squad budget.

    country_limit : int
        Max players per country.

    squad_requirements : dict
        Positional quotas.

    transfer_limits : dict
        Max transfers before each matchday.

    matchdays : list[int]
        Matchdays to optimise.

    Returns
    -------
    pd.DataFrame
    """
    squad_requirements = (
        squad_requirements
        or DEFAULT_SQUAD_REQUIREMENTS
    )

    transfer_limits = (
        transfer_limits
        or DEFAULT_TRANSFER_LIMITS
    )

    matchdays = matchdays or [1, 2, 3]

    df = (
        expected_points_df
        .reset_index(drop=True)
        .copy()
    )

    n_players = len(df)

    model = LpProblem(
        "Fantasy_Optimisation",
        LpMaximize,
    )

    # squad[player, md]
    squad = {
        (i, md): LpVariable(
            f"squad_{i}_{md}",
            cat=LpBinary,
        )
        for i in range(n_players)
        for md in matchdays
    }

    # transfer-in[player, md]
    transfer_in = {
        (i, md): LpVariable(
            f"transfer_in_{i}_{md}",
            cat=LpBinary,
        )
        for i in range(n_players)
        for md in matchdays[1:]
    }

    # --- objective ---
    model += lpSum(
        squad[i, md]
        * df.loc[i, f"gd{md}_points"]
        for i in range(n_players)
        for md in matchdays
    )

    # --- squad constraints ---
    for md in matchdays:

        # squad size
        model += lpSum(
            squad[i, md]
            for i in range(n_players)
        ) == 15

        # budget
        model += lpSum(
            squad[i, md]
            * df.loc[i, "price"]
            for i in range(n_players)
        ) <= budget

        # positional quotas
        for pos, required in squad_requirements.items():
            model += lpSum(
                squad[i, md]
                for i in range(n_players)
                if df.loc[i, "position_fifa"] == pos
            ) == required

        # country limit
        for country in df["team"].unique():
            model += lpSum(
                squad[i, md]
                for i in range(n_players)
                if df.loc[i, "team"] == country
            ) <= country_limit

    # --- transfer limits ---
    for md in matchdays[1:]:

        prev_md = md - 1

        for i in range(n_players):

            model += (
                transfer_in[i, md]
                >= squad[i, md]
                - squad[i, prev_md]
            )

        model += lpSum(
            transfer_in[i, md]
            for i in range(n_players)
        ) <= transfer_limits.get(md, 0)

    # --- solve ---
    model.solve(PULP_CBC_CMD(msg=False))

    # --- output ---
    cols = [
        "player_name_fifa",
        "team",
        "position_fifa",
        "price",
        "caps",
        "goals",
        "percent_selected",
    ]

    points_cols = [
        f"gd{md}_points"
        for md in matchdays
    ]

    out = df[cols + points_cols].copy()

    for md in matchdays:
        out[f"md{md}"] = [
            bool(value(squad[i, md]))
            for i in range(n_players)
        ]

    out["total_expected_points"] = sum(
        out[f"gd{md}_points"]
        * out[f"md{md}"].astype(int)
        for md in matchdays
    )

    out = out[
        out[[f"md{md}" for md in matchdays]]
        .any(axis=1)
    ]

    return (
        out.sort_values(
            "total_expected_points",
            ascending=False,
        )
        .reset_index(drop=True)
    )