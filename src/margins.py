"""Loss/gain margins per party and canton, and the effect of list
connections. See spec sections 4 and 4.6.

Perturbation assumption (spec 4.4) — where added/removed votes come from:
  A: from non-voters. Total valid votes changes; every other party's votes
     stay nominally the same.
  B: from one specific rival party. Zero-sum shift between two parties.
  C (default): proportionally from all other lists in the canton. Total
     valid votes stays constant.
A margin figure without its assumption is meaningless — every result below
carries it explicitly.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import pandas as pd

from src.allocation import allocate_canton

Assumption = Literal["A", "B", "C"]

# "Übrige"/"Autres"/"Altri" pools unrelated scattered/independent lists
# under one party_id per canton — it isn't a real, comparable party, and a
# margin computed for it doesn't mean anything (spec 4.1 concern, raised in
# practice for the heatmaps but equally true for any national ranking).
OTHERS_PARTY_NAME = "Übrige"


def _distribute_delta(rows: list[dict], row_indices: list[int], delta: int) -> list[int]:
    """Split `delta` (int, may be negative) across rows[row_indices] in
    proportion to their current votes (largest-remainder rounding so the
    parts sum exactly to delta). Falls back to an even split if all of the
    selected rows currently have zero votes.
    """
    if not row_indices:
        return []
    weights = [rows[i]["votes"] for i in row_indices]
    total = sum(weights)
    if total == 0:
        weights = [1] * len(row_indices)
        total = len(row_indices)

    raw = [delta * w / total for w in weights]
    parts = [int(x) for x in raw]  # truncate toward zero
    remainder = delta - sum(parts)
    # distribute the leftover +/-1 units to the largest fractional remainders
    order = sorted(range(len(raw)), key=lambda i: abs(raw[i] - parts[i]), reverse=True)
    step = 1 if remainder > 0 else -1
    for i in range(abs(remainder)):
        parts[order[i % len(order)]] += step
    return parts


def apply_perturbation(
    rows: list[dict],
    party_id: int,
    delta: int,
    assumption: Assumption = "C",
    rival_party_id: int | None = None,
) -> list[dict]:
    """Return a copy of `rows` with `delta` votes added to (or removed from,
    if negative) `party_id`'s lists in this canton, taken from/given to
    other lists per `assumption`.
    """
    new_rows = [dict(r) for r in rows]
    target_idx = [i for i, r in enumerate(new_rows) if r["party_id"] == party_id]
    for i, part in zip(target_idx, _distribute_delta(new_rows, target_idx, delta)):
        new_rows[i]["votes"] += part

    if assumption == "A":
        return new_rows  # votes come from/go to non-voters; nobody else changes

    if assumption == "B":
        if rival_party_id is None:
            raise ValueError("assumption 'B' requires rival_party_id")
        other_idx = [i for i, r in enumerate(new_rows) if r["party_id"] == rival_party_id]
    else:  # "C"
        other_idx = [i for i, r in enumerate(new_rows) if r["party_id"] != party_id]

    for i, part in zip(other_idx, _distribute_delta(new_rows, other_idx, -delta)):
        new_rows[i]["votes"] = max(0, new_rows[i]["votes"] + part)

    return new_rows


def party_seats(rows: list[dict], seats: int, party_id: int) -> int:
    """Total seats held by `party_id` in this canton, given `rows`."""
    list_seats = allocate_canton(rows, seats)
    return sum(list_seats[r["list_id"]] for r in rows if r["party_id"] == party_id)


def all_party_seats(rows: list[dict], seats: int) -> dict[int, int]:
    """Seats per party_id in this canton, given `rows`."""
    list_seats = allocate_canton(rows, seats)
    totals: dict[int, int] = {}
    for r in rows:
        totals[r["party_id"]] = totals.get(r["party_id"], 0) + list_seats[r["list_id"]]
    return totals


def _find_threshold(predicate, lo: int, hi: int) -> int:
    """Smallest delta in [lo, hi] for which `predicate(delta)` is True.
    Assumes `predicate` is monotonic (False..False,True..True) over the
    range — true for divisor-method seat counts as one party's vote share
    rises/falls under assumption A or C. Callers must ensure `predicate(hi)`
    is True.
    """
    while lo < hi:
        mid = (lo + hi) // 2
        if predicate(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


@dataclass
class Margin:
    party_id: int
    canton_name: str
    votes_needed: int
    votes_needed_pct: float  # of the party's own current votes in this canton
    other_party_id: int
    assumption: Assumption


def loss_margin(
    df_canton: pd.DataFrame, seats: int, party_id: int, assumption: Assumption = "C"
) -> Margin | None:
    """How many votes `party_id` could lose in this canton before it loses a
    seat (spec 4.2). None if the party holds no seat here.
    """
    rows = df_canton[["list_id", "votes", "main_connection", "sub_connection", "party_id"]].to_dict(
        "records"
    )
    baseline = all_party_seats(rows, seats).get(party_id, 0)
    if baseline == 0:
        return None

    own_votes = sum(r["votes"] for r in rows if r["party_id"] == party_id)

    def loses_seat(delta: int) -> bool:
        perturbed = apply_perturbation(rows, party_id, -delta, assumption)
        return party_seats(perturbed, seats, party_id) < baseline

    if not loses_seat(own_votes):
        # even losing every vote it has doesn't cost a seat (shouldn't
        # happen if baseline > 0, but guard rather than search forever)
        return None

    threshold = _find_threshold(loses_seat, 0, own_votes)
    perturbed_at_threshold = apply_perturbation(rows, party_id, -threshold, assumption)
    after = all_party_seats(perturbed_at_threshold, seats)
    before = all_party_seats(rows, seats)
    gainer = next(
        (pid for pid, s in after.items() if s > before.get(pid, 0)),
        None,
    )

    return Margin(
        party_id=party_id,
        canton_name=df_canton["canton_name"].iloc[0],
        votes_needed=threshold,
        votes_needed_pct=100 * threshold / own_votes if own_votes else 0.0,
        other_party_id=gainer,
        assumption=assumption,
    )


def gain_margin(
    df_canton: pd.DataFrame, seats: int, party_id: int, assumption: Assumption = "C"
) -> Margin | None:
    """How many additional votes `party_id` would need in this canton to
    gain a seat (spec 4.3). None if the party has no list here, or if no
    realistic vote increase yields a seat (e.g. it would need more votes
    than exist among all other lists combined).
    """
    rows = df_canton[["list_id", "votes", "main_connection", "sub_connection", "party_id"]].to_dict(
        "records"
    )
    if not any(r["party_id"] == party_id for r in rows):
        return None

    baseline = all_party_seats(rows, seats).get(party_id, 0)
    others_total = sum(r["votes"] for r in rows if r["party_id"] != party_id)

    def gains_seat(delta: int) -> bool:
        perturbed = apply_perturbation(rows, party_id, delta, assumption)
        return party_seats(perturbed, seats, party_id) > baseline

    upper = others_total if assumption != "A" else max(others_total, 1) * 10
    if not gains_seat(upper):
        return None

    threshold = _find_threshold(gains_seat, 0, upper)
    perturbed_at_threshold = apply_perturbation(rows, party_id, threshold, assumption)
    after = all_party_seats(perturbed_at_threshold, seats)
    before = all_party_seats(rows, seats)
    loser = next(
        (pid for pid, s in before.items() if s > after.get(pid, 0)),
        None,
    )

    own_votes = sum(r["votes"] for r in rows if r["party_id"] == party_id)
    return Margin(
        party_id=party_id,
        canton_name=df_canton["canton_name"].iloc[0],
        votes_needed=threshold,
        votes_needed_pct=100 * threshold / own_votes if own_votes else float("inf"),
        other_party_id=loser,
        assumption=assumption,
    )


def national_closest_seats(
    df: pd.DataFrame, seats_by_canton: pd.Series, assumption: Assumption = "C"
) -> pd.DataFrame:
    """Ranking of the most tightly decided seats nationwide (spec 4.5): for
    every canton and every party holding at least one seat there, the loss
    margin — i.e. how few votes separated that party's last seat from going
    to someone else. No party filter, no highlighting.
    """
    records = []
    for canton_name, group in df.groupby("canton_name", sort=False):
        seats = int(seats_by_canton[canton_name])
        parties_with_seats = (
            group.loc[group["party_name_de"] != OTHERS_PARTY_NAME]
            .groupby("party_id")["seats_won"]
            .sum()
            .loc[lambda s: s > 0]
            .index
        )
        for party_id in parties_with_seats:
            margin = loss_margin(group, seats, int(party_id), assumption)
            if margin is not None:
                records.append(margin.__dict__)

    result = pd.DataFrame.from_records(records)
    if result.empty:
        return result
    return result.sort_values("votes_needed", ascending=True).reset_index(drop=True)


def national_closest_gains(
    df: pd.DataFrame, seats_by_canton: pd.Series, assumption: Assumption = "C"
) -> pd.DataFrame:
    """Nationwide ranking of the closest runner-ups: for every canton and
    every party with at least one list there, the gain margin — i.e. how
    few additional votes would have won it one more seat. The mirror image
    of `national_closest_seats`, from the gain side rather than the loss
    side.
    """
    records = []
    for canton_name, group in df.groupby("canton_name", sort=False):
        seats = int(seats_by_canton[canton_name])
        parties = group.loc[group["party_name_de"] != OTHERS_PARTY_NAME, "party_id"].unique()
        for party_id in parties:
            margin = gain_margin(group, seats, int(party_id), assumption)
            if margin is not None:
                records.append(margin.__dict__)

    result = pd.DataFrame.from_records(records)
    if result.empty:
        return result
    return result.sort_values("votes_needed", ascending=True).reset_index(drop=True)


def canton_total_votes(df_canton: pd.DataFrame) -> int:
    """Total valid votes cast for lists in this canton — used to express a
    margin as a share of the whole cantonal electorate rather than of the
    party's own votes (see heatmaps.py for why)."""
    return int(df_canton["votes"].sum())


def party_vote_share_pct(df_canton: pd.DataFrame, party_id: int) -> float:
    """This party's current % share of the canton's total valid votes,
    aggregated across all of its own lists — Listenstärke % applied at
    party level. The reference point to show next to a margin expressed in
    the same % of canton total convention (how close is that margin to
    where the party already stands)."""
    total_votes = canton_total_votes(df_canton)
    if total_votes == 0:
        return 0.0
    own_votes = df_canton.loc[df_canton["party_id"] == party_id, "votes"].sum()
    return 100 * own_votes / total_votes


def connection_effect(df_canton: pd.DataFrame, seats: int) -> pd.DataFrame:
    """Compare each list's seats with vs. without list connections in this
    canton (spec 4.6): what if `main_connection`/`sub_connection` were
    ignored entirely?
    """
    rows = df_canton[["list_id", "votes", "main_connection", "sub_connection"]].to_dict(
        "records"
    )
    with_conn = allocate_canton(rows, seats)
    rows_no_conn = [dict(r, main_connection="", sub_connection="") for r in rows]
    without_conn = allocate_canton(rows_no_conn, seats)

    out = df_canton[["canton_name", "list_id", "list_name", "party_id"]].copy()
    out["seats_with_connections"] = out["list_id"].map(with_conn)
    out["seats_without_connections"] = out["list_id"].map(without_conn)
    out["difference"] = out["seats_with_connections"] - out["seats_without_connections"]
    return out
