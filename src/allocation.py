"""Hagenbach-Bischoff seat allocation with (recursive) list connections.

Legal basis: Art. 40 ff. BPR. See spec section 2 for the procedure this
implements: a distribution-number pass followed by highest-quotient
allocation of remaining seats, applied first across top-level list
connections (Hauptverbindungen), then recursively within each connection
across sub-connections (Unterlistenverbindungen), then across individual
lists.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil
from typing import Union

import pandas as pd


@dataclass
class ListNode:
    """A single ballot list — a leaf of the connection tree."""

    id: int
    votes: int
    seats: int = 0


@dataclass
class GroupNode:
    """A list connection or sub-connection — an internal node of the tree."""

    key: str
    children: list["Node"]
    seats: int = 0

    @property
    def votes(self) -> int:
        return sum(child.votes for child in self.children)


Node = Union[ListNode, GroupNode]


def distribution_number(total_votes: int, seats: int) -> int:
    """Verteilungszahl: total votes / (seats + 1), rounded up."""
    return ceil(total_votes / (seats + 1))


def allocate_hagenbach_bischoff(votes: list[int], seats: int) -> list[int]:
    """Allocate `seats` among entities with the given `votes` (same order).

    Ties in the highest-quotient step are resolved by entity order (i.e. by
    list number, since callers always pass entities pre-sorted that way) —
    the earlier entity wins, per spec 2.1. A real drawing of lots is not
    implemented since it practically never occurs in the 2023 data; ties
    are left detectable by callers if needed.
    """
    total_votes = sum(votes)
    n = len(votes)
    if seats <= 0 or total_votes == 0:
        return [0] * n

    quota = distribution_number(total_votes, seats)
    assigned = [v // quota for v in votes]

    if sum(assigned) > seats:
        # Pathological edge case: the initial quota-based pass over-
        # allocates. Only possible when several entities' votes divide the
        # quota exactly (e.g. two groups split a canton's votes exactly in
        # half at seats=1) — doesn't occur with the real 2023 data (the
        # 194/194 reproduction confirms this fast path matches the actual
        # result), but the margin search deliberately perturbs vote counts
        # into extreme, synthetic territory to find thresholds and can hit
        # it. Fall back to the fully iterative highest-averages procedure,
        # which is mathematically equivalent to Hagenbach-Bischoff in the
        # ordinary case and — since it assigns exactly `seats` seats one at
        # a time — can never overshoot.
        assigned = [0] * n

    remaining = seats - sum(assigned)
    while remaining > 0:
        best_i = max(
            range(n),
            key=lambda i: (votes[i] / (assigned[i] + 1), -i),
        )
        assigned[best_i] += 1
        remaining -= 1
    return assigned


def _allocate_tree(nodes: list[Node], seats: int) -> None:
    """Allocate `seats` among `nodes` in place, recursing into GroupNodes."""
    result = allocate_hagenbach_bischoff([n.votes for n in nodes], seats)
    for node, n_seats in zip(nodes, result):
        node.seats = n_seats
        if isinstance(node, GroupNode):
            _allocate_tree(node.children, n_seats)


def build_canton_tree(rows: list[dict]) -> list[Node]:
    """Build the (up to) three-level connection tree for one canton's lists.

    `rows` must be pre-sorted by list number (list_id) ascending and each be
    a dict with keys: list_id, votes, main_connection, sub_connection.
    """
    return _build_level(rows, key_field="main_connection", next_level=_build_sub_level)


def _build_sub_level(rows: list[dict]) -> list[Node]:
    return _build_level(rows, key_field="sub_connection", next_level=None)


def _build_level(rows, key_field, next_level) -> list[Node]:
    groups: dict = {}
    order: list = []
    for r in rows:
        key = r[key_field] or ("__leaf__", r["list_id"])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(r)

    nodes: list[Node] = []
    for key in order:
        group_rows = groups[key]
        if isinstance(key, tuple):
            r = group_rows[0]
            nodes.append(ListNode(r["list_id"], r["votes"]))
        elif next_level is None:
            nodes.append(
                GroupNode(key, [ListNode(r["list_id"], r["votes"]) for r in group_rows])
            )
        else:
            nodes.append(GroupNode(key, next_level(group_rows)))
    return nodes


def collect_seats(nodes: list[Node]) -> dict[int, int]:
    """Flatten a tree of allocated nodes to {list_id: seats}."""
    result: dict[int, int] = {}
    for node in nodes:
        if isinstance(node, ListNode):
            result[node.id] = node.seats
        else:
            result.update(collect_seats(node.children))
    return result


def allocate_canton(rows: list[dict], seats: int) -> dict[int, int]:
    """Allocate `seats` among the lists described by `rows` for one canton.

    Handles unconnected lists, two-level (Hauptverbindung only), and
    three-level (Haupt- + Unterlistenverbindung) connections uniformly.
    """
    tree = build_canton_tree(rows)
    _allocate_tree(tree, seats)
    return collect_seats(tree)


def allocate_all_cantons(df: pd.DataFrame, seats_by_canton: pd.Series) -> pd.Series:
    """Run `allocate_canton` for every (non-Majorz) canton in `df`.

    Returns a Series of allocated seats indexed like `df` (aligned to
    df.index), so callers can attach it as a column.
    """
    seats_out = pd.Series(0, index=df.index, dtype=int)
    for canton_name, group in df.groupby("canton_name", sort=False):
        seats = int(seats_by_canton[canton_name])
        rows = group[["list_id", "votes", "main_connection", "sub_connection"]].to_dict(
            "records"
        )
        result = allocate_canton(rows, seats)
        for idx, list_id in zip(group.index, group["list_id"]):
            seats_out.loc[idx] = result[list_id]
    return seats_out
