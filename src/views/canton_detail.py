import pandas as pd
import streamlit as st

from src.allocation import compute_restmandate
from src.margins import canton_total_votes, connection_effect, gain_margin, loss_margin, party_vote_share_pct
from src.views.common import assumption_selector, party_name_lookup, render_disclaimer


def _hauptverbindung_labels(canton_df: pd.DataFrame) -> dict[str, str]:
    """main_connection code -> 'CODE – Partei1, Partei2, ...' label, naming
    which parties are actually grouped together instead of just the raw
    letter code — deduplicated to party level (not list names, which get
    long and usually just repeat one party's own list family)."""
    connected = canton_df[canton_df["main_connection"] != ""]
    labels: dict[str, str] = {}
    for code, group in connected.groupby("main_connection"):
        parties = ", ".join(dict.fromkeys(group["party_name_de"]))
        labels[code] = f"{code} – {parties}"
    return labels


def render(df: pd.DataFrame, seats_by_canton: pd.Series) -> None:
    st.title("Kanton im Detail")
    render_disclaimer()

    proporz_cantons = sorted(seats_by_canton.index)
    canton_name = st.selectbox("Kanton", proporz_cantons)
    canton_df = df[df["canton_name"] == canton_name]
    seats = int(seats_by_canton[canton_name])
    names = party_name_lookup(df)
    total_votes = canton_total_votes(canton_df)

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
                "Aktueller Wähneranteil %": party_vote_share_pct(canton_df, int(party_id)),
                "Verlustmarge (Stimmen)": loss.votes_needed if loss else None,
                "Verlustmarge (%)": 100 * loss.votes_needed / total_votes if loss else None,
                "Sitz ginge an": names.get(loss.other_party_id) if loss else None,
                "Gewinnmarge (Stimmen)": gain.votes_needed if gain else None,
                "Gewinnmarge (%)": 100 * gain.votes_needed / total_votes if gain else None,
                "Sitz käme von": names.get(gain.other_party_id) if gain else None,
            }
        )
    margins_df = pd.DataFrame.from_records(records)
    margins_df = margins_df.sort_values("Aktueller Wähneranteil %", ascending=False).reset_index(drop=True)
    # Format explicitly to plain strings rather than relying on a pandas
    # Styler's na_rep: Streamlit's dataframe renderer only picks up
    # column-specific Styler formatters and falls back to str(NaN)/None for
    # any column without one. `from_records` also silently turns the `None`
    # entries above into float NaN wherever a column is otherwise numeric.
    margins_df["Aktueller Wähneranteil %"] = margins_df["Aktueller Wähneranteil %"].apply(lambda v: f"{v:.2f}%")
    for col in ("Verlustmarge (Stimmen)", "Gewinnmarge (Stimmen)"):
        margins_df[col] = margins_df[col].apply(lambda v: "—" if pd.isna(v) else str(int(v)))
    for col in ("Verlustmarge (%)", "Gewinnmarge (%)"):
        margins_df[col] = margins_df[col].apply(lambda v: "—" if pd.isna(v) else f"{v:.2f}%")
    for col in ("Sitz ginge an", "Sitz käme von"):
        margins_df[col] = margins_df[col].fillna("—")
    st.dataframe(margins_df, use_container_width=True, hide_index=True)
    st.caption(
        "Verlust-/Gewinnmarge in % aller gültigen Stimmen im Kanton — direkt "
        "vergleichbar mit dem aktuellen Wähneranteil daneben. Leere "
        "Verlustmarge: die Partei hat keinen Sitz in diesem Kanton. Leere "
        "Gewinnmarge: kein realistischer Stimmenzuwachs (bis zu den Stimmen "
        "aller anderen Listen zusammen) würde hier zu einem zusätzlichen "
        "Mandat führen."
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
    rows = canton_df[["list_id", "votes", "main_connection", "sub_connection"]].to_dict("records")
    restmandate = compute_restmandate(rows, seats)
    party_shares = {
        int(pid): party_vote_share_pct(canton_df, int(pid)) for pid in canton_df["party_id"].unique()
    }
    hv_labels = _hauptverbindung_labels(canton_df)
    lists_view = canton_df.assign(
        restmandate=canton_df["list_id"].map(restmandate),
        party_share=canton_df["party_id"].map(party_shares),
        hauptverbindung=canton_df["main_connection"].map(lambda c: hv_labels.get(c, "")),
    ).sort_values(["party_share", "votes"], ascending=[False, False])[
        [
            "list_name",
            "party_name_de",
            "votes",
            "list_strength_pct",
            "party_share",
            "seats_won",
            "restmandate",
            "hauptverbindung",
            "sub_connection",
        ]
    ].rename(
        columns={
            "list_name": "Liste",
            "party_name_de": "Partei",
            "votes": "Stimmen",
            "list_strength_pct": "Listenstärke %",
            "party_share": "Aktueller Wähneranteil %",
            "seats_won": "Mandate",
            "restmandate": "Restmandate",
            "hauptverbindung": "Hauptverbindung",
            "sub_connection": "Unterverbindung",
        }
    )
    st.dataframe(
        lists_view.style.format({"Listenstärke %": "{:.2f}", "Aktueller Wähneranteil %": "{:.2f}"}),
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        "Standardmässig sortiert nach Aktueller Wähneranteil % (Partei-"
        "Total), absteigend — grösste Partei zuerst; innerhalb einer Partei "
        "nach Stimmen der einzelnen Liste. 'Listenstärke %' ist der Anteil "
        "dieser einen Liste, 'Aktueller Wähneranteil %' der Anteil der "
        "ganzen Partei (Summe all ihrer Listen) an den gültigen Stimmen im "
        "Kanton. Restmandate: Sitze, die über den Höchstzahl-Rest vergeben "
        "wurden, nicht über die Verteilungszahl direkt — bezogen auf die "
        "Hauptverbindung (bzw. die Liste selbst, falls unverbunden); "
        "Unterlistenverbindungen werden dafür nicht separat betrachtet."
    )
