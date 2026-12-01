import numpy as np
import pandas as pd

from recommender.baselines import MetadataBaseline, metadata_text, smoothed_sentiment
from recommender.evaluation import (
    candidates_per_query,
    held_out_reviews,
    recall_summary,
    retrieval_ranks,
)

# Four restaurants on two axes; two in each city.
MATRIX = np.array([[1, 0], [0.9, 0.1], [0, 1], [0.1, 0.9]], dtype=np.float32)
CITIES = ["Denver", "Aurora", "Denver", "Aurora"]


def test_ranks_overall_and_within_city():
    queries = np.array([[0.9, 0.1], [0.1, 0.9]], dtype=np.float32)
    targets = np.array([1, 3])
    # Overall: row 0 beats row 1 for the first query; row 2 beats row 3 for the second.
    assert retrieval_ranks(queries, MATRIX, targets).tolist() == [1, 1]
    # Within city: rows 1 and 3 (Aurora) only compete with each other.
    assert retrieval_ranks(queries, MATRIX, targets, CITIES).tolist() == [0, 0]


def test_recall_summary_and_random():
    ranks = np.array([0, 3, 12])
    candidates = candidates_per_query(np.array([0, 1, 2]), None, 20)
    out = recall_summary(ranks, candidates)
    assert out["recall@1"] == 1 / 3 and out["recall@5"] == 2 / 3 and out["recall@10"] == 2 / 3
    assert out["random@10"] == 10 / 20


def test_within_city_candidates():
    assert candidates_per_query(np.array([0, 1]), CITIES, 4).tolist() == [2, 2]


def test_held_out_is_older_than_the_indexed_reviews():
    reviews = pd.DataFrame(
        {
            "business_id": ["a"] * 3 + ["b"] * 2,
            "text": ["new", "mid", "old", "b new", "b old"],
            "date": pd.to_datetime(
                ["2021-03-01", "2021-02-01", "2021-01-01", "2020-05-01", "2020-01-01"]
            ),
        }
    )
    held = held_out_reviews(reviews, pd.Index(["a", "b"]), used=1, sample=10)
    assert sorted(held["text"]) == ["b old", "mid"]


def _restaurants():
    return pd.DataFrame(
        {
            "business_id": ["r1", "r2", "r3"],
            "name": ["Pasta Place", "Taco Town", "Pasta Express"],
            "city": ["Denver", "Denver", "Aurora"],
            "categories": ["Italian restaurant", "Mexican restaurant", "Italian restaurant"],
            "stars": [4.5, 4.0, 3.0],
            "review_count": [100, 100, 100],
            "attributes": ["{}"] * 3,
            "price": [None] * 3,
        }
    ).set_index("business_id", drop=False)


def _toy_encoder(texts):
    return np.array(
        [
            [1.0, 0.0] if ("pasta" in t.lower() or "italian" in t.lower()) else [0.0, 1.0]
            for t in texts
        ],
        dtype=np.float32,
    )


def test_metadata_text_and_smoothing():
    r = _restaurants()
    assert metadata_text(r)[0] == "Pasta Place - Italian restaurant"
    s = smoothed_sentiment(pd.Series([1.0, 0.0]), pd.Series([100, 100]))
    assert s.tolist() == [0.75, 0.25]


def test_metadata_baseline_ranks_by_meaning_then_quality():
    from recommender.ranking import Filters

    base = MetadataBaseline(_restaurants(), _toy_encoder)
    assert base.rank("great pasta", k=2) == ["Pasta Place", "Pasta Express"]
    assert base.rank("great pasta", Filters(city="Denver"), k=1) == ["Pasta Place"]
