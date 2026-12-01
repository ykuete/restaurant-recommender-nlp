"""Step 1 (Denver data): Google Maps review files -> restaurants/reviews parquet.

Replaces 01_build_dataset.py when the source is the Denver metro files instead
of the Yelp Open Dataset. Writes the same two files, so steps 02 to 06 run
unchanged.

Usage (from the repository root):
    python scripts/01_build_denver_dataset.py
    python scripts/01_build_denver_dataset.py --city Denver Aurora Lakewood
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from recommender import config  # noqa: E402
from recommender.denver import build_denver_dataset  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--restaurants",
        default=str(config.DATA_DIR / "denver" / "denver_restaurants.parquet"),
        help="Denver restaurant file (one row per place)",
    )
    parser.add_argument(
        "--reviews",
        default=str(config.DATA_DIR / "denver" / "denver_restaurant_reviews.parquet"),
        help="Denver review file (one row per review)",
    )
    parser.add_argument("--out", default=str(config.ARTIFACTS_DIR), help="output folder")
    parser.add_argument(
        "--city",
        nargs="+",
        default=None,
        help="keep only these cities, e.g. --city Denver Aurora (default: all)",
    )
    args = parser.parse_args()

    print(f"Reading {args.restaurants} and {args.reviews} ...")
    restaurants, reviews = build_denver_dataset(
        args.restaurants,
        args.reviews,
        args.out,
        city=args.city,
        restaurants_name=config.RESTAURANTS_FILE,
        reviews_name=config.REVIEWS_FILE,
    )
    print(f"Wrote {restaurants} and {reviews}")
    counts = pd.read_parquet(restaurants, columns=["city"])["city"].value_counts()
    print(f"{counts.sum()} restaurants in {len(counts)} cities. Largest:")
    print(counts.head(15).to_string())


if __name__ == "__main__":
    main()
