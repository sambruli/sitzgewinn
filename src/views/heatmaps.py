import math

import matplotlib
import numpy as np
import pandas as pd
import streamlit as st

from src.margins import OTHERS_PARTY_NAME, canton_total_votes, gain_margin, loss_margin
from src.views.common import assumption_selector, party_name_lookup, render_disclaimer

NA_COLOR = "background-color: #e0e0e0; color: #999;"

# Blend every heatmap color toward white by this fraction so the most
# intense (tightest-margin) cells stay legible and don't read as near-black.
LIGHTEN_FACTOR = 0.35

METRIC_LABELS = {
    "absolute": "Stimmen (absolut)",
    "canton": "% aller gültigen Stimmen im Kanton",
    "party": "% der Parteistimmen",
}


def _party_order(df: pd.DataFrame) -> list[int]:
    """Party columns ordered by how many cantons they field a list in,
    descending — national parties first, then partial-coverage ones (e.g.
    EDU, PdA), then single-canton parties last (whether small, like CSP, or
    large within their canton, like MCG/Lega). 'Übrige' is excluded: it
    pools unrelated small/independent lists under one party_id per canton,
    so a margin computed for it doesn't describe one real party.
    """
    real_parties = df[df["party_name_de"] != OTHERS_PARTY_NAME]
    coverage = real_parties.groupby("party_id")["canton_name"].nunique()
    return list(coverage.sort_values(ascending=False).index)


def _build_matrix(
    df: pd.DataFrame,
    seats_by_canton: pd.Series,
    metric_fn,
    party_order: list[int],
    metric: str,
    assumption: str,
) -> pd.DataFrame:
    """`metric` picks what's shown/colored:
    - "absolute": raw votes needed. Simplest reading, but dominated by
      canton size — a safe seat in a small canton and a tight one in a big
      canton can show similar absolute numbers.
    - "canton": margin as % of the canton's total valid votes. Removes the
      party-size bias that % of a party's own votes has (same absolute vote
      gap reads as tiny for a big party, huge for a small one) and, being a
      percentage, cross-canton size differences too.
    - "party": margin as % of the party's own votes — what spec 4.2/4.3
      defines and what Kanton im Detail shows. Also genuinely interesting
      in its own right (how big a swing this is *for that party*), just not
      directly comparable across parties of very different sizes.
    """
    proporz_cantons = sorted(seats_by_canton.index)
    names = party_name_lookup(df)

    rows: dict[str, dict[str, float]] = {}
    for canton_name in proporz_cantons:
        canton_df = df[df["canton_name"] == canton_name]
        seats = int(seats_by_canton[canton_name])
        total_votes = canton_total_votes(canton_df)
        row: dict[str, float] = {}
        for party_id in party_order:
            party_name = names[party_id]
            if party_id not in canton_df["party_id"].values:
                row[party_name] = np.nan
                continue
            margin = metric_fn(canton_df, seats, int(party_id), assumption)
            if margin is None:
                row[party_name] = np.nan
            elif metric == "absolute":
                row[party_name] = float(margin.votes_needed)
            elif metric == "canton":
                row[party_name] = 100 * margin.votes_needed / total_votes
            else:
                row[party_name] = margin.votes_needed_pct
        rows[canton_name] = row

    matrix = pd.DataFrame.from_dict(rows, orient="index")
    return matrix.reindex(sorted(matrix.index))[[names[p] for p in party_order]]


def _render_heatmap(matrix: pd.DataFrame, cmap_name: str, metric: str) -> None:
    """Render `matrix` as a colored, correctly-sortable table.

    Earlier version converted every cell to a formatted *string* ("n/a"
    included) because Streamlit's dataframe widget ignores a Styler's
    value-formatting for NaN cells (na_rep and a custom formatter both get
    ignored, always showing "None"). That made every column object-dtype,
    which breaks column-header sorting: "10.59" sorts before "2.61"
    lexicographically. Column headers must sort numerically, so the matrix
    stays numeric (NaN and all) here; number formatting is delegated to
    `column_config.NumberColumn`, which Streamlit *does* apply correctly
    without touching the underlying dtype, and colors are attached
    separately via Styler.apply — the two combine fine. The one remaining
    cost: NaN cells show as "None" rather than "n/a" (still visually muted
    via NA_COLOR), since nothing short of stringifying gets rid of that,
    and correct sorting matters more.

    `cmap_name` should be one of the "_r" reversed variants (e.g.
    "Greens_r", "Reds_r") so that the *smallest* values — the tightest,
    most interesting margins — get the most intense color, not the largest.

    Real margins are heavily right-skewed: a handful of huge outliers (an
    isolated seat needing >2000% of a small party's own votes is a real
    value in "party" mode) and most values small and close together. A
    linear — or even a fixed-exponent power-law — color scale still lets a
    big enough outlier dominate the range and squash every "normal" cell
    into a uniformly-dark band, which is the opposite of useful since the
    small values are the interesting ones. A log scale is the standard fix
    for exactly this shape of data: it compresses by *ratio* rather than by
    absolute distance, so it stays well-behaved regardless of how extreme
    the largest outlier is.
    """
    values = matrix.to_numpy(dtype=float)
    finite = values[~np.isnan(values)]
    vmin, vmax = (float(finite.min()), float(finite.max())) if finite.size else (0.0, 1.0)
    log_span = math.log1p(vmax - vmin)
    cmap = matplotlib.colormaps[cmap_name]

    def color_css(v: float) -> str:
        if np.isnan(v):
            return NA_COLOR
        norm = 0.0 if log_span == 0 else math.log1p(v - vmin) / log_span
        r, g, b, _ = cmap(norm)
        r, g, b = (c + (1 - c) * LIGHTEN_FACTOR for c in (r, g, b))
        return f"background-color: rgb({int(r * 255)},{int(g * 255)},{int(b * 255)})"

    colors = matrix.apply(lambda col: col.map(color_css))
    number_format = "%d" if metric == "absolute" else "%.2f"
    column_config = {
        col: st.column_config.NumberColumn(format=number_format) for col in matrix.columns
    }

    st.dataframe(
        matrix.style.apply(lambda _: colors, axis=None),
        column_config=column_config,
        use_container_width=True,
    )


def _render_section(
    df: pd.DataFrame,
    seats_by_canton: pd.Series,
    metric_fn,
    party_order: list[int],
    cmap_name: str,
    title: str,
    spinner_text: str,
    key: str,
    assumption: str,
) -> None:
    metric = st.radio(
        "Anzeige",
        options=list(METRIC_LABELS.keys()),
        format_func=lambda k: METRIC_LABELS[k],
        index=0,
        key=key,
        horizontal=True,
    )
    st.subheader(f"{title} ({METRIC_LABELS[metric]})")
    with st.spinner(spinner_text):
        matrix = _build_matrix(df, seats_by_canton, metric_fn, party_order, metric, assumption)
    _render_heatmap(matrix, cmap_name, metric)


def render(df: pd.DataFrame, seats_by_canton: pd.Series) -> None:
    st.title("Parteien")
    st.markdown(
        "Heatmaps über alle Kantone und Parteien hinweg: Verlust- und "
        "Gewinnmarge nebeneinander, je einmal pro Partei und Kanton."
    )
    render_disclaimer()
    st.caption(
        "Drei Ansichten pro Tabelle, umschaltbar: Stimmen absolut, % aller "
        "gültigen Stimmen im Kanton (parteigrössenneutral, direkt zwischen "
        "Parteien vergleichbar) oder % der Parteistimmen (wie knapp es für "
        "diese Partei selbst war). Farbskala rein numerisch, nicht nach "
        "Partei; je knapper (kleiner der Wert), desto kräftiger die Farbe. "
        "Parteien sind nach Anzahl Kantone sortiert, in denen sie antreten "
        "(verbreitete zuerst). Die Sammelposition 'Übrige' ist "
        "ausgeschlossen (siehe Übersicht). Die sechs Einerwahlkreise "
        "(Majorz: Appenzell Ausserrhoden, Appenzell Innerrhoden, Glarus, "
        "Nidwalden, Obwalden, Uri) sind ausgeschlossen — dort gibt es keine "
        "Proporz-Marge im Sinn dieses Werkzeugs."
    )
    assumption = assumption_selector(key="heatmaps_assumption")
    party_order = _party_order(df)

    _render_section(
        df,
        seats_by_canton,
        loss_margin,
        party_order,
        "Reds_r",
        "Verlustmarge",
        "Berechne Verlustmargen für alle Kantone und Parteien…",
        "loss_metric",
        assumption,
    )

    _render_section(
        df,
        seats_by_canton,
        gain_margin,
        party_order,
        "Greens_r",
        "Gewinnmarge",
        "Berechne Gewinnmargen für alle Kantone und Parteien…",
        "gain_metric",
        assumption,
    )
