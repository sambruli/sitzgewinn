"""Reads and normalizes the BFS "NR - Listen (Kantone)" dataset.

Source: data/raw/sd-t-17.02-NRW2023-listen-appendix.csv (see data/README.md).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
DEFAULT_CSV = DATA_DIR / "sd-t-17.02-NRW2023-listen-appendix.csv"

# See data/README.md for full provenance.
DATA_RETRIEVED_ON = "2026-07-24"

# The six single-seat (Majorz) cantons, excluded from Proporz allocation.
MAJORZ_CANTONS = {
    "Uri",
    "Glarus",
    "Obwalden",
    "Nidwalden",
    "Appenzell Ausserrhoden",
    "Appenzell Innerrhoden",
}

# BFS's own short label for a party occasionally isn't the name it's
# actually known by. "FGA" is BFS's internal code for Zürich's "AL –
# Alternative Liste" (French/Italian code "AVF") — displayed as "AL" here
# since that's the name the party and its voters actually use.
PARTY_NAME_DE_OVERRIDES = {"FGA": "AL"}

COLUMN_MAP = {
    "wahl_jahr": "year",
    "kanton_nummer": "canton_id",
    "kanton_bezeichnung": "canton_name",
    "liste_nummer_bfs": "list_id",
    "liste_nummer_kanton": "list_number_canton",
    "liste_bezeichnung": "list_name",
    "liste_verbindung": "main_connection",
    "liste_unterlistenverbindung": "sub_connection",
    "partei_id": "party_id",
    "partei_bezeichnung_de": "party_name_de",
    "partei_bezeichnung_fr": "party_name_fr",
    "partei_bezeichnung_it": "party_name_it",
    "partei_bezeichnung_en": "party_name_en",
    "anzahl_gewaehlte": "seats_won",
    "stimmen_liste": "votes",
    "listen_staerke": "list_strength_pct",
}


def load_lists(csv_path: Path | str = DEFAULT_CSV) -> pd.DataFrame:
    """Load and normalize the list-level dataset.

    Adds an `is_majorz` column; leaves majorz rows in the frame (callers filter
    them out explicitly rather than having them silently dropped here).
    """
    df = pd.read_csv(csv_path, sep=";", encoding="utf-8")
    df = df.rename(columns=COLUMN_MAP)

    for col in ("main_connection", "sub_connection"):
        df[col] = df[col].fillna("")

    df["party_name_de"] = df["party_name_de"].replace(PARTY_NAME_DE_OVERRIDES)

    df["is_majorz"] = df["canton_name"].isin(MAJORZ_CANTONS)
    df["list_id"] = df["list_id"].astype(int)
    df["party_id"] = df["party_id"].astype(int)
    df["seats_won"] = df["seats_won"].astype(int)
    df["votes"] = df["votes"].astype(int)

    return df.sort_values(["canton_id", "list_id"]).reset_index(drop=True)


def proporz_lists(df: pd.DataFrame) -> pd.DataFrame:
    """The 194-seat subset: all rows except the six Majorz cantons."""
    return df[~df["is_majorz"]].copy()


def canton_seats(df: pd.DataFrame) -> pd.Series:
    """Total seats per canton, indexed by canton_name (from actual results)."""
    return df.groupby("canton_name")["seats_won"].sum()
