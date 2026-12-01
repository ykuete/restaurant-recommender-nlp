"""Denver ingestion: Google Maps review files -> restaurant and review parquet.

Turns the Denver metro files (denver_restaurants.parquet and
denver_restaurant_reviews.parquet, Google Local Reviews format) into the same
two artifacts that recommender.pipeline builds from the Yelp dataset, with the
same columns. Everything after step 1 (fine-tuning, sentiment, index, API)
then runs unchanged.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from recommender.pipeline import RESTAURANT_COLUMNS, as_city_list, normalize_city, unify_city_case

# These patterns extract the city immediately before the Colorado ZIP code and
# isolate Google's translated text when a review also includes its original.
# "..., 1155 S Havana St unit 35, Aurora, CO 80012" -> "Aurora"
_CITY = re.compile(r",\s*([^,]+?),\s*CO\s+\d{5}")
_TRANSLATED = re.compile(r"\(Translated by Google\)\s*(.*?)\s*(?:\(Original\)|$)", re.S)

# Keep the output schema aligned with the review table expected by the pipeline.
REVIEW_COLUMNS = ["review_id", "business_id", "user_id", "stars", "text", "date"]


def city_from_address(address: object) -> str | None:
    """City name from a Google Maps address, or None when it has no 'City, CO 12345' part."""
    # Ignore missing or non-text addresses; otherwise extract and normalize the city.
    if not isinstance(address, str):
        return None
    match = _CITY.search(address)
    return normalize_city(match.group(1)) if match else None


def clean_google_text(text: object) -> str:
    """Keep the English part of Google's '(Translated by Google) ... (Original) ...' reviews."""
    # Return an empty string for invalid input so it can be filtered downstream.
    if not isinstance(text, str):
        return ""
    match = _TRANSLATED.search(text)
    return (match.group(1) if match else text).strip()


def to_restaurants(raw: pd.DataFrame, city: str | Sequence[str] | None = None) -> pd.DataFrame:
    """Map denver_restaurants.parquet to the pipeline's restaurant columns.

    Google has no price level, dietary attributes or open/closed flag, so
    attributes is empty and every place counts as open. Places whose address
    has no city are dropped (the API needs a city for every card).
    """
    # Rename/map Google fields to the Yelp-compatible schema; supply defaults
    # for fields Google does not provide and retain address coordinates as extras.
    df = pd.DataFrame(
        {
            "business_id": raw["gmap_id"],
            "name": raw["business_name"],
            "city": raw["address"].map(city_from_address),
            "state": "CO",
            "stars": raw["business_rating"].astype(float),
            "review_count": raw["business_review_count"].astype(int),
            "is_open": 1,
            "attributes": json.dumps({}),
            "categories": raw["categories"].fillna(""),
            "address": raw["address"],
            "latitude": raw["latitude"],
            "longitude": raw["longitude"],
        }
    )
    # Remove places without a usable city and duplicate place IDs, then apply
    # the pipeline's city casing and optional requested-city filter.
    df = df.dropna(subset=["city"]).drop_duplicates(subset=["business_id"])
    df = df.assign(city=unify_city_case(df["city"]))
    wanted = {c.casefold() for c in as_city_list(city)}
    if wanted:
        df = df[df["city"].str.casefold().isin(wanted)]
    # Return columns in the canonical order, with a clean zero-based index.
    extra = ["address", "latitude", "longitude"]
    return df[RESTAURANT_COLUMNS + extra].reset_index(drop=True)


def to_reviews(raw: pd.DataFrame, business_ids: set[str]) -> pd.DataFrame:
    """Map denver_restaurant_reviews.parquet to the pipeline's review columns."""
    # Ignore reviews for places removed during restaurant selection.
    df = raw[raw["gmap_id"].isin(business_ids)]
    # Construct a stable row ID, normalize field types, extract translated text,
    # and convert Google's millisecond timestamps to datetimes.
    df = pd.DataFrame(
        {
            "review_id": df["gmap_id"]
            + ":"
            + df["user_id"].astype(str)
            + ":"
            + df["review_time"].astype(str),
            "business_id": df["gmap_id"],
            "user_id": df["user_id"].astype(str),
            "stars": df["rating"].astype(int),
            "text": df["review_text"].map(clean_google_text),
            "date": pd.to_datetime(df["review_time"], unit="ms"),
        }
    )
    # Discard blank reviews and repeated user/review-text pairs for a business.
    df = df[df["text"] != ""]
    df = df.drop_duplicates(subset=["business_id", "user_id", "text"])
    # Match the shared pipeline schema and reset row numbering.
    return df[REVIEW_COLUMNS].reset_index(drop=True)


def build_denver_dataset(
    restaurants_file: str | Path,
    reviews_file: str | Path,
    out_dir: str | Path,
    city: str | Sequence[str] | None = None,
    restaurants_name: str = "restaurants.parquet",
    reviews_name: str = "reviews.parquet",
) -> tuple[Path, Path]:
    """Write restaurants.parquet and reviews.parquet from the Denver files."""
    # Ensure the destination exists before reading, transforming, and writing data.
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Read the restaurant data, then only the review fields needed for conversion.
    restaurants = to_restaurants(pd.read_parquet(restaurants_file), city)
    columns = ["gmap_id", "user_id", "rating", "review_text", "review_time"]
    reviews = to_reviews(
        pd.read_parquet(reviews_file, columns=columns), set(restaurants["business_id"])
    )
    # Keep only restaurants with at least one usable review so both files describe
    # the same set of businesses.
    restaurants = restaurants[restaurants["business_id"].isin(reviews["business_id"])]

    # Persist both canonical tables and return their paths to the caller.
    restaurants_path = out_dir / restaurants_name
    reviews_path = out_dir / reviews_name
    restaurants.to_parquet(restaurants_path, index=False)
    reviews.to_parquet(reviews_path, index=False)
    return restaurants_path, reviews_path
