import pandas as pd
import pytest

from src.loader import canton_seats, load_lists, proporz_lists
from src.margins import (
    all_party_seats,
    apply_perturbation,
    connection_effect,
    gain_margin,
    loss_margin,
    national_closest_gains,
    national_closest_seats,
    party_seats,
    party_vote_share_pct,
)


def _canton(df: pd.DataFrame, name: str) -> pd.DataFrame:
    return df[df["canton_name"] == name]


def test_loss_margin_threshold_is_tight_for_a_real_canton():
    df = proporz_lists(load_lists())
    seats_by_canton = canton_seats(df)
    zh = _canton(df, "Zürich")
    seats = int(seats_by_canton["Zürich"])

    parties_with_seats = zh.groupby("party_id")["seats_won"].sum()
    parties_with_seats = parties_with_seats[parties_with_seats > 0].index

    checked = 0
    for party_id in parties_with_seats:
        margin = loss_margin(zh, seats, int(party_id))
        if margin is None:
            continue
        checked += 1
        rows = zh[["list_id", "votes", "main_connection", "sub_connection", "party_id"]].to_dict(
            "records"
        )
        baseline = party_seats(rows, seats, int(party_id))

        at_threshold = apply_perturbation(rows, int(party_id), -margin.votes_needed, "C")
        assert party_seats(at_threshold, seats, int(party_id)) == baseline - 1

        if margin.votes_needed > 0:
            below_threshold = apply_perturbation(rows, int(party_id), -(margin.votes_needed - 1), "C")
            assert party_seats(below_threshold, seats, int(party_id)) == baseline

        assert margin.votes_needed >= 0
        assert margin.other_party_id is not None
        assert margin.other_party_id != party_id

    assert checked > 0


def test_gain_margin_returns_none_without_a_list_in_canton():
    df = proporz_lists(load_lists())
    seats_by_canton = canton_seats(df)
    zh = _canton(df, "Zürich")
    seats = int(seats_by_canton["Zürich"])

    unused_party_id = -1
    assert gain_margin(zh, seats, unused_party_id) is None


def test_connection_effect_conserves_total_seats_per_canton():
    df = proporz_lists(load_lists())
    seats_by_canton = canton_seats(df)

    for canton_name in ["Zürich", "Bern / Berne", "Vaud"]:
        canton_df = _canton(df, canton_name)
        seats = int(seats_by_canton[canton_name])
        effect = connection_effect(canton_df, seats)
        assert effect["seats_with_connections"].sum() == seats
        assert effect["seats_without_connections"].sum() == seats


def test_national_closest_gains_never_has_an_unresolved_loser():
    # Regression test for a real bug: at extreme perturbation levels (e.g. a
    # small party needing ~all of its own votes again to gain a seat), the
    # quota-based Hagenbach-Bischoff fast path could overshoot the seat
    # count in a sub-allocation, leaving no party detectably down a seat.
    # Fixed in allocation.py by falling back to full iteration on overshoot.
    df = proporz_lists(load_lists())
    seats_by_canton = canton_seats(df)
    gains = national_closest_gains(df, seats_by_canton)

    assert not gains.empty
    assert gains["other_party_id"].notna().all(), gains[gains["other_party_id"].isna()]


def test_allocation_never_over_or_under_shoots_seat_count_under_perturbation():
    df = proporz_lists(load_lists())
    seats_by_canton = canton_seats(df)
    for canton_name in ["Jura", "Zürich", "Zug"]:
        canton_df = _canton(df, canton_name)
        seats = int(seats_by_canton[canton_name])
        rows = canton_df[
            ["list_id", "votes", "main_connection", "sub_connection", "party_id"]
        ].to_dict("records")
        for party_id in canton_df["party_id"].unique():
            for delta_fraction in (0.5, 1.0, 2.0, 5.0):
                own_votes = sum(r["votes"] for r in rows if r["party_id"] == party_id)
                delta = int(own_votes * delta_fraction)
                perturbed = apply_perturbation(rows, int(party_id), delta, "C")
                assert sum(all_party_seats(perturbed, seats).values()) == seats


def test_party_vote_shares_sum_to_100_percent_of_canton():
    df = proporz_lists(load_lists())
    zh = _canton(df, "Zürich")
    shares = [party_vote_share_pct(zh, int(pid)) for pid in zh["party_id"].unique()]
    assert sum(shares) == pytest.approx(100.0, abs=1e-6)


def test_national_closest_seats_sorted_ascending_and_nonempty():
    df = proporz_lists(load_lists())
    seats_by_canton = canton_seats(df)
    ranking = national_closest_seats(df, seats_by_canton)

    assert not ranking.empty
    assert list(ranking["votes_needed"]) == sorted(ranking["votes_needed"])
    assert set(ranking.columns) >= {
        "party_id",
        "canton_name",
        "votes_needed",
        "votes_needed_pct",
        "other_party_id",
        "assumption",
    }
