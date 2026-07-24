"""Shared helpers for the Streamlit views: the mandatory uncertainty
disclaimer (spec 5.3), party-name lookup, and the perturbation-assumption
selector (spec 4.4).
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

UNCERTAINTY_NOTICE = (
    "Diese Zahlen beschreiben die Wahl 2023. Sie sind keine Prognose für 2027. "
    "Parteistärken und Listenverbindungen ändern sich zwischen den Wahlen."
)

# Spec 4.4 names three possible assumptions (A: from non-voters, B: from one
# specific rival party, C: proportionally from all other lists). B needs an
# explicit rival to be chosen per row, which none of the aggregate views
# here do, so it isn't offered as a toggle. A and C are.
ASSUMPTION_LABELS = {
    "C": "proportional von/zu allen anderen Listen im Kanton (Standard)",
    "A": "von/zu der Nichtwählerschaft",
}

ASSUMPTION_EXPLANATION = (
    "Verlust- und Gewinnmargen beruhen auf einer Annahme: Wenn eine Partei "
    "Stimmen verliert oder gewinnt — woher kommen diese Stimmen, bzw. wohin "
    "gehen sie?\n\n"
    "**C — proportional von/zu allen anderen Listen im Kanton (Standard).** "
    "Verliert eine Partei zum Beispiel 1000 Stimmen, gewinnen alle anderen "
    "Listen im Kanton zusammen 1000 Stimmen dazu, aufgeteilt im Verhältnis "
    "ihrer bisherigen Stimmenzahl — das Total der gültigen Stimmen im "
    "Kanton bleibt dabei unverändert.\n\n"
    "**A — von/zu der Nichtwählerschaft.** Die Partei gewinnt oder verliert "
    "Stimmen, alle anderen Parteien bleiben nominal gleich; das Total der "
    "gültigen Stimmen im Kanton ändert sich entsprechend.\n\n"
    "Eine dritte Annahme (B — von/zu einer bestimmten Gegenpartei) ist "
    "denkbar, aber hier nicht wählbar: sie bräuchte eine explizit gewählte "
    "Gegenpartei pro Zeile, was in einer Rangliste oder Heatmap keine "
    "eindeutige Bedeutung hat.\n\n"
    "**Wichtig:** Verlustmarge einer Partei X und Gewinnmarge einer anderen "
    "Partei Y müssen sich nicht entsprechen, selbst wenn X als 'Verliererin' "
    "bei Y's Gewinnmarge auftaucht (oder umgekehrt) — 'X verliert Stimmen an "
    "alle anderen proportional' und 'Y gewinnt Stimmen von allen anderen "
    "proportional' sind unterschiedliche Verschiebungen, keine Umkehrungen "
    "voneinander. Beide Zahlen sind für sich genommen korrekt."
)


def render_disclaimer() -> None:
    st.info(UNCERTAINTY_NOTICE, icon="ℹ️")


def assumption_selector(key: str) -> str:
    with st.expander("Woher kommen die verschobenen Stimmen? (Perturbationsannahme)"):
        st.markdown(ASSUMPTION_EXPLANATION)
    return st.radio(
        "Perturbationsannahme",
        options=list(ASSUMPTION_LABELS.keys()),
        format_func=lambda k: f"{k} — {ASSUMPTION_LABELS[k]}",
        index=0,
        key=key,
        horizontal=True,
    )


def party_name_lookup(df: pd.DataFrame) -> pd.Series:
    """party_id -> German party name, from the BFS-provided mapping."""
    return df.drop_duplicates("party_id").set_index("party_id")["party_name_de"]


def party_shares_by_canton(df: pd.DataFrame) -> pd.Series:
    """Every (canton, party)'s current % share of that canton's total valid
    votes — Listenstärke % aggregated to party level. Indexed by
    (canton_name, party_id); used as the reference point shown next to a
    margin expressed in the same % of canton total convention.
    """
    party_votes = df.groupby(["canton_name", "party_id"])["votes"].sum()
    canton_totals = df.groupby("canton_name")["votes"].sum()
    return 100 * party_votes / party_votes.index.get_level_values("canton_name").map(canton_totals)


def render_ranking_table(
    ranking: pd.DataFrame,
    names: pd.Series,
    canton_totals: pd.Series,
    party_shares: pd.Series,
    votes_col_label: str,
    other_party_col_name: str,
) -> None:
    """Shared table for the national loss-margin (Knappste Mandate) and
    gain-margin (Grösste Herausforderer) rankings: absolute votes and % of
    the canton's total valid votes, both sortable by clicking the header,
    plus the party's current vote share right next to the margin % for
    direct comparison.
    """
    pct_col = "% aller Stimmen im Kanton"
    share_col = "Aktueller Wähneranteil %"
    share_index = pd.MultiIndex.from_arrays([ranking["canton_name"], ranking["party_id"]])
    ranking = ranking.assign(
        Partei=ranking["party_id"].map(names),
        **{
            other_party_col_name: ranking["other_party_id"].map(names),
            pct_col: 100 * ranking["votes_needed"] / ranking["canton_name"].map(canton_totals),
            share_col: party_shares.reindex(share_index).to_numpy(),
        },
    )
    ranking = ranking.rename(columns={"canton_name": "Kanton", "votes_needed": votes_col_label})
    display_cols = ["Kanton", "Partei", votes_col_label, share_col, pct_col, other_party_col_name]
    st.dataframe(
        ranking[display_cols].style.format({share_col: "{:.2f}%", pct_col: "{:.2f}%"}),
        use_container_width=True,
        hide_index=True,
    )
