"""Step 4 of the offline pipeline: evaluate the recommender against baselines.

1. Retrieval Recall@k: for up to --sample restaurants, take one older review
   that was NOT used to build the restaurant vectors, use it as the query, and
   check whether its own restaurant ranks in the top k. Reported against all
   restaurants and within the restaurant's own city (what the app does), for
   our review-based vectors and for the metadata baseline.
2. Twenty test queries: hybrid top 5 next to the popularity baseline and the
   metadata baseline, with empty columns for two teammates to mark each
   result relevant or not.

Writes docs/evaluation.md (or --out).

Usage (from the repository root):
    python scripts/04_evaluate.py --city Denver --model-name "MiniLM fine-tuned on Yelp (10 cities)"
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from recommender import config  # noqa: E402
from recommender.baselines import MetadataBaseline, load_sentiment_file  # noqa: E402
from recommender.evaluation import (  # noqa: E402
    KS,
    candidates_per_query,
    held_out_reviews,
    recall_summary,
    retrieval_ranks,
)
from recommender.preprocessing import clean_reviews  # noqa: E402
from recommender.ranking import Engine, Filters  # noqa: E402

TEST_QUERIES = [
    "quiet date-night spot with great pasta",
    "fast, cheap lunch",
    "brunch with great coffee and no long wait",
    "vegan-friendly tacos",
    "lively place for a group birthday",
    "authentic ramen on a cold night",
    "best cheesesteak, no frills",
    "romantic dinner with a good wine list",
    "family-friendly pizza with friendly staff",
    "late-night food after a concert",
    "gluten-free options that actually taste good",
    "sushi worth the price",
    "cozy coffee shop to work from",
    "spicy food, big portions, low prices",
    "outdoor seating for a summer evening",
    "fresh seafood with a view",
    "quick breakfast before work",
    "fancy anniversary dinner",
    "good vegetarian Indian food",
    "dessert place with amazing pastries",
]


def recall_results(engine: Engine, metadata: MetadataBaseline | None, held: pd.DataFrame) -> dict:
    """Recall for each (method, setting) pair."""
    queries = engine.encoder(held["text"].tolist())
    r = engine.restaurants
    results = {}

    # Our vectors: matrix rows follow r["row"].
    rows = r.loc[held["business_id"], "row"].to_numpy()
    city_of_row = pd.Series(r["city"].to_numpy(), index=r["row"].to_numpy()).sort_index()
    city_by_row = city_of_row.reindex(range(len(engine.matrix))).fillna("").to_numpy()
    for setting, groups in (("all", None), ("city", city_by_row)):
        ranks = retrieval_ranks(queries, engine.matrix, rows, groups)
        results[("ours", setting)] = recall_summary(
            ranks, candidates_per_query(rows, groups, len(engine.matrix))
        )

    # Metadata baseline: vectors follow the order of r.
    if metadata is not None:
        rows = r.index.get_indexer(held["business_id"])
        cities = r["city"].fillna("").to_numpy()
        for setting, groups in (("all", None), ("city", cities)):
            ranks = retrieval_ranks(queries, metadata.vectors, rows, groups)
            results[("metadata", setting)] = recall_summary(
                ranks, candidates_per_query(rows, groups, len(metadata.vectors))
            )
    return results


def recall_lines(results: dict) -> list[str]:
    lines = []
    titles = {
        "city": "Within the restaurant's own city (what the app does; compare this one)",
        "all": "Against every restaurant in the index",
    }
    for setting in ("city", "all"):
        ours = results[("ours", setting)]
        meta = results.get(("metadata", setting))
        lines += [
            f"### {titles[setting]}",
            "",
            f"Average candidates per query: {ours['candidates']:.0f}.",
            "",
            "| Metric | Review-based (ours) | Metadata baseline | Random |",
            "| --- | --- | --- | --- |",
        ]
        for k in KS:
            m = f"{meta[f'recall@{k}']:.1%}" if meta else "-"
            lines.append(
                f"| Recall@{k} | {ours[f'recall@{k}']:.1%} | {m} | {ours[f'random@{k}']:.2%} |"
            )
        lines.append("")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the recommender.")
    parser.add_argument("--artifacts", default=str(config.ARTIFACTS_DIR))
    parser.add_argument("--city", default=None, help="restrict the 20 test queries to one city")
    parser.add_argument("--sample", type=int, default=1000)
    parser.add_argument("--out", default="docs/evaluation.md")
    parser.add_argument("--model-name", default=None, help="label for the embedding model")
    parser.add_argument(
        "--sentiment-file",
        default=None,
        help="business_sentiment_score CSV: quality signal for the metadata baseline",
    )
    parser.add_argument("--no-metadata", action="store_true", help="skip the metadata baseline")
    args = parser.parse_args()

    engine = Engine.load(args.artifacts)
    reviews = clean_reviews(pd.read_parquet(Path(args.artifacts) / config.REVIEWS_FILE))
    held = held_out_reviews(
        reviews, engine.restaurants.index, used=config.REVIEWS_PER_RESTAURANT, sample=args.sample
    )
    metadata = None
    if not args.no_metadata:
        quality = load_sentiment_file(args.sentiment_file) if args.sentiment_file else None
        metadata = MetadataBaseline(engine.restaurants, engine.encoder, quality)

    r = engine.restaurants
    lines = [
        "# Evaluation",
        "",
        f"Generated by `scripts/04_evaluate.py` on {date.today().isoformat()}.",
        "",
        f"- Embedding model: {args.model_name or 'not specified'}",
        f"- Restaurants indexed: {len(r)} in {r['city'].nunique()} cities",
        "",
        "## Retrieval recall",
        "",
    ]
    results = recall_results(engine, metadata, held) if len(held) else {}
    if results:
        lines += [
            f"{len(held)} held-out reviews (not used to build the index) used as queries. "
            "Recall@k = share of queries whose own restaurant ranks in the top k; "
            "random = what chance would give on the same candidates. The metadata baseline "
            "embeds 'name - categories' instead of review text.",
            "",
            *recall_lines(results),
        ]
    else:
        lines += ["Not enough reviews per restaurant to hold one out.", ""]

    filters = Filters(city=args.city) if args.city else None
    lines += [
        "## Test queries: hybrid vs baselines",
        "",
        "Two teammates mark each top-5 result relevant (y) or not (n). The hybrid passes "
        "if it has more relevant results than each baseline overall."
        + (f" All queries are restricted to {args.city}." if args.city else ""),
        "",
    ]
    popular = [x["name"] for x in engine.baseline(filters, k=5)]
    for query in TEST_QUERIES:
        hybrid = [x["name"] for x in engine.rank(query, filters, k=5)]
        meta = metadata.rank(query, filters, k=5) if metadata else []
        lines += [
            f"### {query}",
            "",
            "| # | Hybrid | Relevant? | Popularity | Relevant? | Metadata | Relevant? |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for i in range(5):
            cells = [col[i] if i < len(col) else "" for col in (hybrid, popular, meta)]
            lines.append(f"| {i + 1} | {cells[0]} |  | {cells[1]} |  | {cells[2]} |  |")
        lines.append("")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print(f"Wrote {out}")
    for (method, setting), summary in results.items():
        recalls = {k: round(v, 3) for k, v in summary.items() if k.startswith("recall")}
        print(method, setting, recalls)


if __name__ == "__main__":
    main()
