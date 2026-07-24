import pandas as pd
import streamlit as st

from src.margins import national_closest_seats
from src.views.common import (
    assumption_selector,
    party_name_lookup,
    party_shares_by_canton,
    render_disclaimer,
    render_ranking_table,
)


def render(df: pd.DataFrame, seats_by_canton: pd.Series) -> None:
    st.title("Knappste Mandate")
    st.markdown(
        "Über alle Kantone und Parteien hinweg: die am knappsten entschiedenen "
        "Mandate, sortiert nach Stimmendifferenz. Ohne Parteifilter, ohne "
        "Hervorhebung — die Sortierung folgt ausschliesslich der Kennzahl. "
        "Beide Spalten sind anklickbar sortierbar: Stimmen absolut, oder % "
        "aller gültigen Stimmen im Kanton (nicht % der Parteistimmen — das "
        "liesse kleine Parteien systematisch riesig und grosse systematisch "
        "winzig erscheinen; % aller Stimmen im Kanton nimmt zugleich einen "
        "Teil der Verzerrung heraus, die die absolute Zahl zugunsten kleiner "
        "Kantone hat)."
    )
    render_disclaimer()
    assumption = assumption_selector(key="closest_seats_assumption")

    names = party_name_lookup(df)
    canton_totals = df.groupby("canton_name")["votes"].sum()
    party_shares = party_shares_by_canton(df)

    with st.spinner("Berechne Margen für alle Kantone…"):
        losses = national_closest_seats(df, seats_by_canton, assumption=assumption)
    render_ranking_table(
        losses, names, canton_totals, party_shares, "Stimmen bis Sitzverlust", "Partei, an die der Sitz ginge"
    )
    st.caption(
        f"{len(losses)} Mandate ausgewertet (alle 194 Proporzmandate, "
        "je einmal pro Partei mit Sitz im Kanton). Einerwahlkreise (Majorz) "
        "sind hier nicht enthalten. Die Sammelposition 'Übrige' ist "
        "ausgeschlossen, da sie unterschiedliche kleine/unabhängige Listen "
        "unter einer Partei-ID zusammenfasst."
    )
