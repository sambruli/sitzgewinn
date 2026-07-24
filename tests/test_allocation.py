"""Core acceptance test: does our Hagenbach-Bischoff implementation
reproduce the actual 2023 result? Until this passes 194/194, no margin
figures may be trusted or shown (see spec section 3). This runs the exact
same check the app's Validierung view shows (src/validation.py).
"""
from src.allocation import allocate_hagenbach_bischoff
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
