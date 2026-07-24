import streamlit as st

from src.validation import reproduce_2023


def render() -> None:
    st.title("Validierung")
    st.markdown(
        "Bevor irgendeine Margenzahl angezeigt wird, muss die Implementierung "
        "beweisen, dass sie korrekt rechnet: die Sitzverteilung 2023 wird aus "
        "den tatsächlichen Stimmenzahlen neu berechnet und Liste für Liste mit "
        "dem im Datensatz ausgewiesenen Resultat verglichen. Dies ist kein "
        "Debugging-Artefakt, sondern Teil des Produkts — es macht die Zahlen "
        "für Dritte überprüfbar."
    )

    result = reproduce_2023()

    if result["passed"]:
        st.success(
            f"{result['mandates_reproduced']} / {result['mandates_total']} "
            "Proporzmandate reproduziert"
        )
    else:
        st.error(
            f"{result['mandates_reproduced']} / {result['mandates_total']} "
            "Proporzmandate reproduziert — Margenzahlen sind bis zur Behebung "
            "nicht verlässlich und werden in den anderen Ansichten nicht angezeigt."
        )

    st.caption(
        f"Datenquelle: {result['resource_name']}. Abrufdatum: {result['retrieved_on']}."
    )

    st.subheader("Kantone: Soll/Ist-Vergleich")
    per_canton = result["per_canton"].rename(
        columns={
            "canton_name": "Kanton",
            "seats_soll": "Mandate (Soll)",
            "seats_ist": "Mandate (Ist, berechnet)",
            "lists_mismatched": "Abweichende Listen",
            "ok": "OK",
        }
    )
    st.dataframe(per_canton, use_container_width=True, hide_index=True)

    if not result["mismatches"].empty:
        st.subheader("Abweichende Listen")
        st.dataframe(result["mismatches"], use_container_width=True, hide_index=True)
