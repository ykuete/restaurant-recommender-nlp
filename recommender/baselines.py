"""Metadata baseline: match the query against what a restaurant *is*, not
what reviewers *say* about it.

Adapted from Luke's prototype (modified_recommender.py): each
restaurant is embedded from "name - categories", and the final score mixes
that semantic match with a smoothed quality score:

    score = alpha * semantic + (1 - alpha) * quality

Quality is the smoothed sentiment score from business_sentiment_score when
it is given, otherwise the weighted rating. Used in the evaluation to show
how much embedding review text adds over metadata alone.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from recommender.ranking import Filters, apply_filters, weighted_rating


def metadata_text(restaurants: pd.DataFrame) -> list[str]:
    return (restaurants["name"].fillna("") + " - " + restaurants["categories"].fillna("")).tolist()


def smoothed_sentiment(scores: pd.Series, counts: pd.Series, m: float = 100) -> pd.Series:
    """Pull scores with few reviews toward the mean (same idea as weighted_rating)."""
    c = scores.mean()
    return (scores * counts + m * c) / (counts + m)


def load_sentiment_file(path) -> pd.Series:
    """business_sentiment_score (CSV) -> smoothed score per business_id."""
    df = pd.read_csv(path)
    smoothed = smoothed_sentiment(df["sentiment_score"], df["business_review_count"])
    return pd.Series(smoothed.to_numpy(), index=df["gmap_id"].astype(str))


def _minmax(values: np.ndarray) -> np.ndarray:
    lo, hi = float(np.min(values)), float(np.max(values))
    return (values - lo) / max(hi - lo, 1e-9)


class MetadataBaseline:
    """Rows follow `restaurants` (the engine's restaurant table, indexed by business_id)."""

    def __init__(
        self,
        restaurants: pd.DataFrame,
        encoder,
        quality: pd.Series | None = None,
        alpha: float = 0.7,
    ):
        self.restaurants = restaurants
        self.encoder = encoder
        self.alpha = alpha
        self.vectors = np.asarray(encoder(metadata_text(restaurants)), dtype=np.float32)
        if quality is None:
            quality = weighted_rating(restaurants)
        q = quality.reindex(restaurants.index).astype(float)
        q = q.fillna(q.mean() if q.notna().any() else 0.5).to_numpy()
        self.quality = _minmax(q)

    def rank(self, query: str, filters: Filters | None = None, k: int = 5) -> list[str]:
        """Names of the top-k restaurants for a query."""
        candidates = apply_filters(self.restaurants, filters)
        if candidates.empty:
            return []
        rows = self.restaurants.index.get_indexer(candidates.index)
        semantic = _minmax(self.vectors[rows] @ self.encoder([query])[0])
        score = self.alpha * semantic + (1 - self.alpha) * self.quality[rows]
        top = np.argsort(-score)[:k]
        return candidates["name"].iloc[top].tolist()
