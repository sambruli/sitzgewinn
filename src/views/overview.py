import streamlit as st

from src.views.common import render_disclaimer


def render() -> None:
    st.title("Sitzgewinn")
    st.markdown(
        """
Ein Rechner für Sitzmargen bei Schweizer Nationalratswahlen: wie knapp war
das letzte Mandat einer Partei in einem Kanton wirklich entschieden — und
wie viele Stimmen hätten für ein zusätzliches Mandat gefehlt?

## Grundhaltung

Dieses Werkzeug ist **parteineutral**. Es zeigt, wo das Wahlsystem eng ist —
nicht, wer gewinnen sollte. Keine Partei ist hervorgehoben oder
vorausgewählt; alle Auswertungen laufen über alle Parteien gleich. Filter
nach Partei sind möglich, aber eine bewusste Nutzerhandlung.

## Was das Werkzeug rechnet

- Reproduziert die Sitzzuteilung 2023 (Hagenbach-Bischoff, Art. 40 ff. BPR),
  inklusive zwei- und dreistufiger Listenverbindungen, und vergleicht sie
  Liste für Liste mit dem tatsächlichen Resultat (siehe **Validierung**).
- Berechnet daraus, wie viele Stimmen bis zum Verlust bzw. Gewinn eines
  Mandats gefehlt hätten (**Verlust-** und **Gewinnmarge**).
- Zeigt, welchen Effekt die Listenverbindungen 2023 auf die Sitzverteilung
  hatten — eine Auswertung, die es öffentlich sonst nicht gibt.

## Was es nicht rechnet

- Keine Prognose für 2027 oder andere zukünftige Wahlen.
- Keine Ständeratssitze (Majorz) — nur der Nationalrat.
- Die sechs Einerwahlkreise (AI, AR, GL, NW, OW, UR) werden als Majorz
  ausgewiesen, nicht in die Margen-Berechnung einbezogen.

## Datenquelle

BFS via opendata.swiss, Datensatz "Eidgenössische Wahlen 2023", Ressource
"NR – Listen (Kantone)". Details, Abrufdatum und bekannte Eigenheiten der
Daten: siehe `data/README.md` im Repository.

## Methode in Kürze

Erste Verteilung über eine Verteilungszahl (Total gültige Parteistimmen /
(Mandate + 1), aufgerundet), danach Restmandate einzeln an den jeweils
höchsten Quotienten (Stimmen / (bisherige Mandate + 1)). Bei Listenverbindungen
läuft die Verteilung zuerst über den Verbund, danach innerhalb des Verbunds
über Unterverbindungen und einzelne Listen. Rechtsgrundlage: Art. 40 ff. BPR.

## Grenzen

Für Margen wird angenommen, woher verschobene Stimmen kommen (siehe
Perturbationsannahme in der Kanton-Ansicht); das Ergebnis hängt von dieser
Annahme ab und ist explizit ausgewiesen. Die Gewinnmarge hängt zusätzlich von
den Listenverbindungen 2023 ab — ändern sich diese 2027, ändert sich auch das
Ergebnis.
"""
    )
    render_disclaimer()
