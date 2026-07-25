# Sitzgewinn 🪑

[![Licence: CC BY-NC-SA 4.0](https://img.shields.io/badge/licence-CC%20BY--NC--SA%204.0-lightgrey.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](requirements.txt)
[![Streamlit](https://img.shields.io/badge/built%20with-Streamlit-ff4b4b.svg)](https://streamlit.io)
[![Reproduktionstest](https://img.shields.io/badge/2023%20Reproduktion-194%2F194-brightgreen.svg)](tests/test_allocation.py)

Ein Rechner für Sitzmargen bei Schweizer Nationalratswahlen. Reimplementiert
das Sitzzuteilungsverfahren (Hagenbach-Bischoff) inklusive Listenverbindungen,
verifiziert sich gegen das tatsächliche Resultat 2023, und berechnet daraus,
wie knapp einzelne Mandate entschieden wurden.

## Ausführen

```bash
pip install -r requirements.txt
pytest                     # Reproduktionstest und Margen-Tests
streamlit run app.py       # App lokal starten
```

## Grundhaltung

Dieses Werkzeug ist **parteineutral**. Es zeigt, wo das Wahlsystem eng ist —
nicht, wer gewinnen sollte. Keine Partei ist im Default hervorgehoben,
vorausgewählt oder farblich betont; alle Auswertungen laufen über alle
Parteien gleich. Filter nach Partei sind möglich, aber eine bewusste
Nutzerhandlung. Es gibt keine Wertung, keine Prognose, keine Empfehlung im
UI-Text.

## Was das Werkzeug rechnet

- Die Proporz-Sitzverteilung 2023 für die 194 Mandate in den 20
  Mehrfachwahlkreisen, inklusive zwei- und dreistufiger Listenverbindungen
  (Haupt- und Unterlistenverbindungen).
- Einen Reproduktionstest gegen das tatsächliche Resultat, Liste für Liste
  (siehe **Validierung**-Ansicht und `tests/test_allocation.py`).
- Verlust- und Gewinnmargen je Partei und Kanton: wie viele Stimmen bis zum
  Verlust bzw. Gewinn eines Mandats gefehlt hätten.
- Die nationale Rangliste der am knappsten entschiedenen Mandate, und
  spiegelbildlich dazu die "Nächste Herausforderer"-Rangliste: wer am
  wenigsten Stimmen für ein zusätzliches Mandat gebraucht hätte.
- Den Effekt der Listenverbindungen 2023: welche Sitze wären ohne sie anders
  vergeben worden.

## Was es nicht rechnet

- **Keine Prognose.** Die Zahlen beschreiben die Wahl 2023, nicht 2027 oder
  eine andere zukünftige Wahl. Parteistärken und Listenverbindungen ändern
  sich zwischen den Wahlen.
- Keinen Ständerat (Majorz) — nur den Nationalrat.
- Die sechs Einerwahlkreise (Appenzell Ausserrhoden, Appenzell Innerrhoden,
  Glarus, Nidwalden, Obwalden, Uri) werden als Majorz ausgewiesen, nicht in
  die Margen-Berechnung einbezogen.

## Methode

Rechtsgrundlage: Art. 40 ff. BPR (Bundesgesetz über die politischen Rechte).

Erste Verteilung über eine Verteilungszahl (gültige Parteistimmen / (Mandate
+ 1), aufgerundet); jede Liste erhält so viele Mandate, wie die
Verteilungszahl darin enthalten ist. Restmandate gehen einzeln an den
höchsten Quotienten (Stimmen / (bisherige Mandate + 1)), wiederholt bis alle
Mandate vergeben sind. Verbundene Listen (Listenverbindungen) werden für die
erste Stufe zusammengezählt; die zugeteilten Mandate werden anschliessend
nach demselben Verfahren innerhalb des Verbunds verteilt — bei
Unterlistenverbindungen dreistufig (Hauptverbindung → Unterverbindung →
Einzelliste). Implementiert als rekursiver Verbindungsbaum
([`src/allocation.py`](src/allocation.py)), nicht als Spezialfall-Code.

Details und Rechtsgrundlage-Fussnoten: siehe Docstrings in
`src/allocation.py`.

## Verifikation

Vor jeder Margenzahl muss die Implementierung beweisen, dass sie korrekt
rechnet: Aus den tatsächlichen Stimmenzahlen 2023 wird die Sitzverteilung neu
berechnet und Liste für Liste mit dem im Datensatz ausgewiesenen Resultat
verglichen. Dieser Test läuft als `pytest` (`tests/test_allocation.py`) und
ist zusätzlich in der App sichtbar (Ansicht **Validierung**). Aktueller
Stand: **194 / 194 Proporzmandate reproduziert**. Solange dieser Test nicht
besteht, zeigt die App keine Margenzahlen an, sondern eine Fehlermeldung.

## Datenquelle

BFS via opendata.swiss, Datensatz "Eidgenössische Wahlen 2023", Ressource
"NR – Listen (Kantone)", abgerufen über die CKAN-API des Portals (nicht über
eine hartkodierte URL). Details, Abrufdatum, Spaltenstruktur und bekannte
Eigenheiten der Daten: siehe [`data/README.md`](data/README.md).

Die App liest ausschliesslich aus der lokalen Kopie unter `data/raw/`, nicht
live von der API — das macht das Deployment reproduzierbar und unabhängig
von der Verfügbarkeit des Portals.

## Perturbationsannahme

Für Verlust- und Gewinnmargen muss angenommen werden, woher verschobene
Stimmen kommen bzw. wohin sie gehen. Drei Annahmen sind denkbar:

- **A** — von/zu der Nichtwählerschaft. Das Total ändert sich, alle anderen
  Parteien bleiben nominal gleich.
- **B** — von/zu einer bestimmten Gegenpartei. Nullsummen-Verschiebung
  zwischen zwei Parteien.
- **C** — proportional von/zu allen anderen Listen im Kanton. Das Total
  bleibt konstant.

**Die App verwendet durchgehend C**, ohne UI-Auswahl zwischen den dreien: A
und B brauchen je eine zusätzliche, politisch nicht neutral zu beantwortende
Setzung (wie stark ändert sich die Wahlbeteiligung; welche Partei genau ist
die Gegenpartei), während C ohne eine solche Setzung auskommt und das Total
unverändert lässt. Eine Auswahl zwischen A und C anzubieten, änderte das
Ergebnis in der Praxis kaum (die verschobenen Stimmen sind meist klein
gegenüber dem kantonalen Total), aber verlangte vom Ergebnis unbeteiligten
Lesern eine Entscheidung ohne echten Erkenntnisgewinn — deshalb keine
Auswahl, aber eine ausführliche Erklärung direkt bei den Margentabellen
(`src/views/common.py`, `render_assumption_note`). Annahme B bleibt als
Funktion in `src/margins.py` verfügbar, ist aber in keiner Ansicht verdrahtet
(sie bräuchte eine explizit gewählte Gegenpartei pro Zeile).

## Heatmaps: eine andere Normierung als in den übrigen Ansichten

Verlust- und Gewinnmarge sind gemäss Spec als % der *eigenen* Parteistimmen
definiert (so zeigen sie Kanton im Detail und Knappste Mandate/Nächste
Herausforderer). Für die Heatmaps, wo alle Parteien nebeneinander in einer
Farbskala verglichen werden, verzerrt diese Definition systematisch: derselbe
absolute Stimmenunterschied liest sich bei einer grossen Partei winzig und
bei einer kleinen riesig — ein Artefakt des Nenners, nicht der tatsächlichen
Knappheit. Die Heatmaps zeigen deshalb dieselbe absolute Stimmenzahl als %
der *gültigen Stimmen im ganzen Kanton* — das nimmt den Grössenbias der
Partei UND die Grössenunterschiede zwischen Kantonen heraus, bei
gleichbleibend verständlicher Prozent-Skala. Ausserdem: Parteien sind nach
Anzahl Kantone sortiert, in denen sie eine Liste haben (verbreitete zuerst,
Einzelkantons-Parteien wie MCG/Lega zuletzt), die Sammelposition "Übrige"
ist ausgeschlossen (kein reales Vergleichsobjekt), und die Farbintensität ist
umgekehrt zur üblichen Konvention: der knappste (kleinste) Wert bekommt die
kräftigste Farbe, nicht der grösste.

## Repo-Struktur

```
Sitzgewinn/
├── README.md
├── LICENSE                  # CC BY-NC-SA 4.0
├── requirements.txt
├── app.py                   # Streamlit entry point
├── src/
│   ├── allocation.py        # Hagenbach-Bischoff, Listenverbindungen
│   ├── margins.py           # Verlust-, Gewinnmarge, Perturbation
│   ├── loader.py             # Einlesen, Normalisieren
│   ├── validation.py         # Reproduktionstest (geteilt zwischen App und pytest)
│   └── views/                # Streamlit-Ansichten
├── tests/
│   ├── test_allocation.py    # inkl. Reproduktion 2023 (194/194)
│   └── test_margins.py
└── data/
    ├── README.md              # Herkunft, Abrufdatum, bekannte Eigenheiten
    └── raw/
```

## Lizenz und Nachnutzung

CC BY-NC-SA 4.0 (siehe [LICENSE](LICENSE)) — nicht-kommerzielle Nachnutzung
mit Namensnennung und unter derselben Lizenz ist ausdrücklich erwünscht,
analog zu [werstimmtwie](https://werstimmtwie.ch/). Datenquelle (BFS via
opendata.swiss) unterliegt deren eigenen Nutzungsbedingungen, siehe
[`data/README.md`](data/README.md).

## Offene Punkte (bewusst nicht umgesetzt)

- Ständerat (Majorz).
- Anwendung auf die Wahlen 2027, sobald die Listen vorliegen.
- Zeitreihe über mehrere Wahljahre (BFS-Daten ab 1991 verfügbar).
- Französische und italienische UI-Version.
