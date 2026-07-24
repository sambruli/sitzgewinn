import pandas as pd
import streamlit as st

from src.margins import connection_effect, gain_margin, loss_margin
from src.views.common import assumption_selector, party_name_lookup, render_disclaimer


def render(df: pd.DataFrame, seats_by_canton: pd.Series) -> None:
    st.title("Kanton im Detail")
    render_disclaimer()

    proporz_cantons = sorted(seats_by_canton.index)
    canton_name = st.selectbox("Kanton", proporz_cantons)
    canton_df = df[df["canton_name"] == canton_name]
    seats = int(seats_by_canton[canton_name])
    names = party_name_lookup(df)

    st.subheader("Verlust- und Gewinnmargen pro Partei")
    assumption = assumption_selector(key="canton_detail_assumption")

    parties_in_canton = sorted(canton_df["party_id"].unique())
    records = []
    for party_id in parties_in_canton:
        loss = loss_margin(canton_df, seats, int(party_id), assumption)
        gain = gain_margin(canton_df, seats, int(party_id), assumption)
        records.append(
            {
                "Partei": names.get(party_id, str(party_id)),
                "Verlustmarge (Stimmen)": loss.votes_needed if loss else None,
                "Verlustmarge (%)": loss.votes_needed_pct if loss else None,
                "Sitz ginge an": names.get(loss.other_party_id) if loss else None,
                "Gewinnmarge (Stimmen)": gain.votes_needed if gain else None,
                "Gewinnmarge (%)": gain.votes_needed_pct if gain else None,
                "Sitz käme von": names.get(gain.other_party_id) if gain else None,
            }
        )
    margins_df = pd.DataFrame.from_records(records)
    # Format explicitly to plain strings rather than relying on a pandas
    # Styler's na_rep: Streamlit's dataframe renderer only picks up
    # column-specific Styler formatters and falls back to str(NaN)/None for
    # any column without one. `from_records` also silently turns the `None`
    # entries above into float NaN wherever a column is otherwise numeric.
    for col in ("Verlustmarge (Stimmen)", "Gewinnmarge (Stimmen)"):
        margins_df[col] = margins_df[col].apply(lambda v: "—" if pd.isna(v) else str(int(v)))
    for col in ("Verlustmarge (%)", "Gewinnmarge (%)"):
        margins_df[col] = margins_df[col].apply(lambda v: "—" if pd.isna(v) else f"{v:.2f}%")
    for col in ("Sitz ginge an", "Sitz käme von"):
        margins_df[col] = margins_df[col].fillna("—")
    st.dataframe(margins_df, use_container_width=True, hide_index=True)
    st.caption(
        "Leere Verlustmarge: die Partei hat keinen Sitz in diesem Kanton. "
        "Leere Gewinnmarge: kein realistischer Stimmenzuwachs (bis zu den "
        "Stimmen aller anderen Listen zusammen) würde hier zu einem "
        "zusätzlichen Mandat führen."
    )

    st.subheader("Effekt der Listenverbindungen")
    st.caption(
        "Sitzverteilung ein zweites Mal gerechnet, diesmal ohne "
        "Listenverbindungen — welche Sitze wären ohne die Verbindungen 2023 "
        "anders vergeben worden?"
    )
    effect = connection_effect(canton_df, seats)
    changed = effect[effect["difference"] != 0]
    if changed.empty:
        st.write("Keine Änderung: in diesem Kanton hätten die Listenverbindungen 2023 kein Mandat verschoben.")
    else:
        display = changed[["list_name", "seats_with_connections", "seats_without_connections", "difference"]].rename(
            columns={
                "list_name": "Liste",
                "seats_with_connections": "Mandate mit Verbindungen",
                "seats_without_connections": "Mandate ohne Verbindungen",
                "difference": "Differenz",
            }
        )
        st.dataframe(display, use_container_width=True, hide_index=True)

    st.subheader(f"Listen ({seats} Mandate)")
    lists_view = canton_df[
        [
            "list_name",
            "party_name_de",
            "votes",
            "list_strength_pct",
            "main_connection",
            "sub_connection",
            "seats_won",
        ]
    ].rename(
        columns={
            "list_name": "Liste",
            "party_name_de": "Partei",
            "votes": "Stimmen",
            "list_strength_pct": "Listenstärke %",
            "main_connection": "Hauptverbindung",
            "sub_connection": "Unterverbindung",
            "seats_won": "Mandate",
        }
    )
    st.dataframe(
        lists_view.style.format({"Listenstärke %": "{:.2f}"}),
        use_container_width=True,
        hide_index=True,
    )
