"""Core acceptance test: does our Hagenbach-Bischoff implementation
reproduce the actual 2023 result? Until this passes 194/194, no margin
figures may be trusted or shown (see spec section 3). This runs the exact
same check the app's Validierung view shows (src/validation.py).
"""
from src.allocation import allocate_hagenbach_bischoff, compute_restmandate
from src.loader import canton_seats, load_lists, proporz_lists
from src.validation import reproduce_2023


def test_quota_overshoot_edge_case_never_exceeds_seat_count():
    # Two entities split the vote exactly in half: quota = ceil(total/2) =
    # total/2 exactly, so both floor-divide to 1 with only 1 seat to give —
    # the initial quota pass overshoots and must fall back to iteration.
    assigned = allocate_hagenbach_bischoff([8094, 8094], 1)
    assert sum(assigned) == 1
    assigned = allocate_hagenbach_bischoff([100, 100, 100], 2)
    assert sum(assigned) == 2


def test_reproduces_2023_result_194_of_194():
    result = reproduce_2023()
    assert result["mismatches"].empty, (
        f"{len(result['mismatches'])} list(s) mismatched:\n"
        f"{result['mismatches'].to_string()}"
    )
    assert result["mandates_total"] == 194
    assert result["mandates_reproduced"] == 194
    assert result["passed"]


def test_per_canton_seat_totals_are_respected():
    result = reproduce_2023()
    per_canton = result["per_canton"]
    assert per_canton["ok"].all(), per_canton[~per_canton["ok"]]


def test_restmandate_never_exceeds_seats_and_is_never_negative():
    df = proporz_lists(load_lists())
    seats_by_canton = canton_seats(df)
    for canton_name in ["Zürich", "Jura", "Zug", "Bern / Berne"]:
        canton_df = df[df["canton_name"] == canton_name]
        seats = int(seats_by_canton[canton_name])
        rows = canton_df[["list_id", "votes", "main_connection", "sub_connection"]].to_dict(
            "records"
        )
        restmandate = compute_restmandate(rows, seats)
        assert all(r >= 0 for r in restmandate.values())
        assert sum(restmandate.values()) <= seats
        # every list that actually has a row gets an entry, even if 0
        assert set(restmandate.keys()) == set(canton_df["list_id"])


def test_restmandate_never_exceeds_a_lists_own_seats():
    df = proporz_lists(load_lists())
    seats_by_canton = canton_seats(df)
    zh = df[df["canton_name"] == "Zürich"]
    seats = int(seats_by_canton["Zürich"])
    rows = zh[["list_id", "votes", "main_connection", "sub_connection"]].to_dict("records")
    restmandate = compute_restmandate(rows, seats)
    seats_won = zh.set_index("list_id")["seats_won"]
    for list_id, r in restmandate.items():
        assert r <= seats_won[list_id]
