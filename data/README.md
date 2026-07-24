# Datenquelle

## Herkunft

Dataset: "Eidgenössische Wahlen 2023" (BFS via opendata.swiss)
- Dataset page: https://opendata.swiss/de/dataset/eidg-wahlen-2023
- CKAN API (used to resolve resource URLs, not hardcoded download links):
  `https://ckan.opendata.swiss/api/3/action/package_show?id=eidg-wahlen-2023`
- API/portal documentation: https://bfspoku.github.io/wd-poku/index.html

Resource used: **"NR – Listen (Kantone)"** — one row per list per canton, with votes,
seats won, list connections, and party mapping.

Retrieved: 2026-07-24.

Files under `data/raw/`:
- `sd-t-17.02-NRW2023-listen-appendix.csv` — primary source used by the app (CSV,
  semicolon-delimited).
- `sd-t-17.02-NRW2023-listen.json` — same data as JSON, kept for cross-checking.
- `sd-t-17.02-NRW2023-metadaten.json` — dataset metadata (candidate counts, seat
  counts per canton, etc.), for reference.
- `_package_metadata.json` — raw CKAN `package_show` response captured at retrieval
  time, kept only as provenance (resource IDs, creation timestamps). Not read by the
  app.

The app reads exclusively from these local files, not live from the API, so that
deployment is reproducible and independent of the portal's availability.

## Structure (verified against the actual file, not assumed)

CSV, `;`-delimited, UTF-8 encoded (no BOM), one row per list per canton. Columns:

| Column | Meaning |
|---|---|
| `wahl_jahr` | Election year (2023 for all rows) |
| `kanton_nummer` | Canton number (BFS numbering, 1–26) |
| `kanton_bezeichnung` | Canton name |
| `liste_nummer_bfs` | List number (national/BFS numbering) |
| `liste_nummer_kanton` | List number as used within the canton |
| `liste_bezeichnung` | List label as printed on the ballot |
| `liste_verbindung` | Main list connection (Hauptverbindung), e.g. `A`, `B`. Empty if none. |
| `liste_unterlistenverbindung` | Sub-list connection (Unterlistenverbindung), e.g. `A1`, `A2`. Empty if none. |
| `partei_id` | Party ID — the BFS-provided party mapping. Use this directly; no separate `party_mapping.csv` is needed. |
| `partei_bezeichnung_de/fr/it/en` | Party name per language |
| `anzahl_gewaehlte` | Seats won by this list |
| `stimmen_liste` | Total votes for this list (Parteistimmen) |
| `listen_staerke` | List strength as % of cantonal valid votes |

638 rows total, covering all 26 cantons, 200 seats.

### Majorz cantons (Einerwahlkreise)

Six cantons elect a single seat by Majorz, not Proporz: **UR, GL, OW, NW, AR, AI**
(kanton_bezeichnung: Uri, Glarus, Obwalden, Nidwalden, Appenzell Ausserrhoden,
Appenzell Innerrhoden). In the data they appear as one row per candidate (not per
party list), with `liste_verbindung` / `liste_unterlistenverbindung` always empty and
`partei_id` pointing at the candidate's party. One row per canton also carries
`liste_bezeichnung = "Vereinzelte / Autres / Altri"` (partei_id 35, "Übrige") for
scattered write-in votes; it never wins a seat.

These six cantons (6 seats) must be excluded from the Hagenbach-Bischoff allocation
and margin calculations, and shown separately in the UI as Majorz seats — not
silently dropped. The remaining 194 seats across 20 cantons are Proporz.

### Party mapping

`partei_id` + `partei_bezeichnung_de/fr/it/en` are provided directly by BFS in this
file. No separate `data/party_mapping.csv` was necessary — aggregating lists to
parties is a simple group-by on `partei_id` per canton.

## Known quirks (per spec, verified where possible)

- Definitive results were published 2023-11-30.
- BFS republished the Nationalrat files on 2024-05-24 with minor corrections that do
  not affect the election result. The JSON payload's internal `timestamp` field in
  the file we retrieved reads `2024-04-24T17:41:24`; the CKAN resource record shows
  no `last_modified` date. We could not independently confirm which of the two
  publication passes this snapshot corresponds to — treat the local copy as the
  reference and re-download if a discrepancy with official totals turns up during
  verification (see `tests/test_allocation.py`).
- There was a correction to the publicly reported national party strengths
  (Parteistärken) for 2023. This dataset ("NR – Listen") reports votes and seats at
  list/canton level, not the national Parteistärken figure, so it is not directly
  affected — noted here for completeness per the spec.
- Data reflects the state after the 2023 election. The Schaffhausen Ständerat
  by-election of 2025-06-29 (following BGE 1C_467/2024) is not reflected and is
  irrelevant to the Nationalrat in any case — noted for completeness.
