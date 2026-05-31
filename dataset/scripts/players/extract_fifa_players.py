# player_parser.py

from typing import List, Dict, Any
import pandas as pd
import unicodedata
import re


def flatten_player(player: Dict[str, Any]) -> Dict[str, Any]:
    """
    Flatten a single player JSON record.
    """
    row = {
        "id": player.get("id"),
        "first_name": player.get("firstName"),
        "last_name": player.get("lastName"),
        "known_name": player.get("knownName"),
        "squad_id": player.get("squadId"),
        "position": player.get("position"),
        "price": player.get("price"),
        "status": player.get("status"),
        "match_status": player.get("matchStatus"),
        "percent_selected": player.get("percentSelected"),
        "one_to_watch": player.get("oneToWatch"),
        "one_to_watch_text": player.get("oneToWatchText"),
        "fifa_id": player.get("fifaId"),
        "qualification_round_ids": player.get(
            "qualificationRoundIds", []
        ),
    }

    # Flatten roundsSelected
    rounds_selected = player.get("roundsSelected", {})
    for round_id, value in rounds_selected.items():
        row[f"round_selected_{round_id}"] = value

    # Flatten stats
    stats = player.get("stats", {})
    row.update({
        "total_points": stats.get("totalPoints"),
        "avg_points": stats.get("avgPoints"),
        "form": stats.get("form"),
        "last_round_points": stats.get("lastRoundPoints"),
        "round_points": stats.get("roundPoints", []),
        "next_fixture_active_round": stats.get(
            "nextFixtureFromActiveRound"
        ),
        "next_fixture_scheduled_round": stats.get(
            "nextFixtureFromScheduledRound"
        ),
    })

    return row


def players_json_to_dataframe(
    players_json: list[dict]
) -> pd.DataFrame:
    """
    Convert FIFA fantasy JSON into a flattened dataframe.
    Uses knownName if present, otherwise firstName + lastName.
    """
    rows = [flatten_player(player) for player in players_json]
    fifa_df = pd.DataFrame(rows)

    fifa_df["player_name"] = fifa_df.apply(
        lambda row: (
            row["known_name"]
            if pd.notna(row["known_name"])
            and str(row["known_name"]).strip()
            else f"{row['first_name']} {row['last_name']}".strip()
        ),
        axis=1,
    )

    return fifa_df


def normalize_player_name(name: str) -> str:
    """
    Normalize names for fuzzy-safe joins.

    Example:
    'Aït-Nouri' -> 'ait nouri'
    'Tomáš Holeš' -> 'tomas holes'
    """
    if pd.isna(name):
        return ""

    # Remove accents
    name = unicodedata.normalize("NFKD", str(name))
    name = "".join(c for c in name if not unicodedata.combining(c))

    # Lowercase
    name = name.lower()

    # Replace punctuation with spaces
    name = re.sub(r"[-']", " ", name)

    # Remove extra chars
    name = re.sub(r"[^a-z0-9 ]", "", name)

    # Collapse whitespace
    name = re.sub(r"\s+", " ", name).strip()

    return name


def merge_player_data(
    fifa_df: pd.DataFrame,
    transfermarkt_df: pd.DataFrame,
    how: str = "left"
) -> pd.DataFrame:
    """
    Merge Transfermarkt data onto FIFA fantasy data.
    Keeps all FIFA fantasy players.
    """

    fifa = fifa_df.copy()
    transfermarkt = transfermarkt_df.copy()

    # Normalize names
    fifa["player_name_key"] = fifa[
        "player_name"
    ].apply(normalize_player_name)

    transfermarkt["player_name_key"] = transfermarkt[
        "player_name"
    ].apply(normalize_player_name)

    merged = fifa.merge(
        transfermarkt,
        on="player_name_key",
        how=how,  # keep all FIFA players
        suffixes=("_fifa", "_transfermarkt"),
    )

    return merged.drop(columns=["player_name_key"])