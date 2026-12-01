"""Retrieval metrics shared by scripts/04_evaluate.py and the tests.

A held-out review (one not used to build the restaurant vectors) is used as a
query; its own restaurant is the right answer. Two settings:

- overall: ranked against every restaurant in the index
- within city: ranked only against restaurants in the same city, as the app
  does once a city is chosen. This is the number to compare across datasets
  of different sizes.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

KS = (1, 5, 10)


def held_out_reviews(
    reviews: pd.DataFrame, business_ids: pd.Index, used: int, sample: int, seed: int = 42
) -> pd.DataFrame:
    """One review per restaurant, the first one older than the `used` most recent."""
    ordered = reviews.sort_values("date", ascending=False)
    rank_in_restaurant = ordered.groupby("business_id").cumcount()
    held = ordered[rank_in_restaurant == used]
    held = held[held["business_id"].isin(business_ids)]
    return held.sample(min(sample, len(held)), random_state=seed)


def retrieval_ranks(
    query_vecs: np.ndarray,
    matrix: np.ndarray,
    target_rows: np.ndarray,
    row_groups: Sequence | None = None,
) -> np.ndarray:
    """0-based rank of each query's target row (0 = ranked first).

    With row_groups (e.g. the city of every matrix row), each query only
    competes against rows in its target's group.
    """
    sims = query_vecs @ matrix.T
    target = sims[np.arange(len(target_rows)), target_rows]
    beats = sims > target[:, None]
    if row_groups is not None:
        groups = np.asarray(row_groups, dtype=object)
        beats &= groups[None, :] == groups[target_rows][:, None]
    return beats.sum(axis=1)


def candidates_per_query(target_rows: np.ndarray, row_groups: Sequence | None, n_rows: int):
    """How many restaurants each query was ranked against."""
    if row_groups is None:
        return np.full(len(target_rows), n_rows)
    groups = pd.Series(np.asarray(row_groups, dtype=object))
    sizes = groups.map(groups.value_counts()).to_numpy()
    return sizes[target_rows]


def recall_summary(ranks: np.ndarray, candidates: np.ndarray, ks=KS) -> dict:
    """Recall@k and what random ranking would give on the same candidates."""
    out = {"queries": int(len(ranks)), "candidates": float(np.mean(candidates))}
    for k in ks:
        out[f"recall@{k}"] = float((ranks < k).mean()) if len(ranks) else 0.0
        out[f"random@{k}"] = float(np.mean(np.minimum(k / candidates, 1.0))) if len(ranks) else 0.0
    return out
