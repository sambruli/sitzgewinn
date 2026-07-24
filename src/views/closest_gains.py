import pandas as pd
import streamlit as st

from src.margins import national_closest_gains
from src.views.common import (
    assumption_selector,
    party_name_lookup,
    party_shares_by_canton,
    render_disclaimer,
    render_ranking_table,
)


def render(df: pd.DataFrame, seats_by_canton: pd.Series) -> None:
    st.title("Grösste Herausforderer")
    st.markdown(
        "Die Kehrseite von Knappste Mandate: über alle Kantone und Parteien "
        "hinweg, wer am wenigsten Stimmen für ein zusätzliches Mandat "
        "gebraucht hätte. Ohne Parteifilter, ohne Hervorhebung. Beide "
        "Spalten sind anklickbar sortierbar: Stimmen absolut, oder % aller "
        "gültigen Stimmen im Kanton."
    )
    render_disclaimer()
    assumption = assumption_selector(key="closest_gains_assumption")

    names = party_name_lookup(df)
    canton_totals = df.groupby("canton_name")["votes"].sum()
    party_shares = party_shares_by_canton(df)

    with st.spinner("Berechne Gewinnmargen für alle Kantone…"):
        gains = national_closest_gains(df, seats_by_canton, assumption=assumption)
    render_ranking_table(
        gains, names, canton_totals, party_shares, "Stimmen bis Sitzgewinn", "Partei, die den Sitz abgeben müsste"
    )
    st.caption(
        f"{len(gains)} Partei-Kanton-Kombinationen ausgewertet. Hängt von den "
        "Listenverbindungen 2023 ab (siehe Kanton im Detail). Diese Zahlen "
        "sind nicht symmetrisch zu Knappste Mandate: 'Partei X verliert "
        "Stimmen an alle anderen proportional' und 'Partei Y gewinnt "
        "Stimmen von allen anderen proportional' sind unterschiedliche "
        "Verschiebungen, auch wenn X und Y im selben Kanton als Gegenspieler "
        "auftauchen (siehe Perturbationsannahme oben)."
    )
