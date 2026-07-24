"""Reproduction check against the actual 2023 result (spec section 3).

Until this passes 194/194, no margin figures may be trusted or shown — the
app gates on `reproduce_2023()["passed"]` before rendering any margin view.
Shared between `tests/test_allocation.py` and the Validierung view so both
run the exact same check.
"""
from __future__ import annotations

import pandas as pd

from src.allocation import allocate_all_cantons
from src.loader import DATA_RETRIEVED_ON, canton_seats, load_lists, proporz_lists

RESOURCE_NAME = "NR - Listen (Kantone), BFS/opendata.swiss, eidg-wahlen-2023"


def reproduce_2023() -> dict:
    df = load_lists()
    proporz = proporz_lists(df)
    seats_by_canton = canton_seats(proporz)
    computed = allocate_all_cantons(proporz, seats_by_canton)

    result = proporz.assign(computed_seats=computed)
    result["diff"] = result["computed_seats"] - result["seats_won"]
    result["match"] = result["diff"] == 0

    per_canton = (
        result.groupby("canton_name")
        .agg(
            seats_soll=("seats_won", "sum"),
            seats_ist=("computed_seats", "sum"),
            lists_mismatched=("match", lambda s: int((~s).sum())),
        )
        .reset_index()
        .assign(ok=lambda d: (d["seats_soll"] == d["seats_ist"]) & (d["lists_mismatched"] == 0))
    )

    total_seats = int(seats_by_canton.sum())
    # a seat that moved from list A to list B shows up as -1/+1: one mismatched mandate
    mandates_mismatched = int(result["diff"].abs().sum() // 2)
    mandates_reproduced = total_seats - mandates_mismatched

    return {
        "passed": mandates_mismatched == 0,
        "mandates_total": total_seats,
        "mandates_reproduced": mandates_reproduced,
        "retrieved_on": DATA_RETRIEVED_ON,
        "resource_name": RESOURCE_NAME,
        "mismatches": result.loc[
            ~result["match"],
            ["canton_name", "list_id", "list_name", "votes", "seats_won", "computed_seats"],
        ],
        "per_canton": per_canton,
    }
