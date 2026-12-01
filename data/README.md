# Data

Raw review datasets are not committed to this repo (see `.gitignore`). TasteLens uses two sources, each for its own job:

| Source | Used for | Files |
| --- | --- | --- |
| Yelp Open Dataset (10 US/Canadian cities) | training the embedding model, benchmark evaluation | `yelp_academic_dataset_business.json`, `yelp_academic_dataset_review.json` |
| Google Maps reviews, Denver metro ([Google Local Reviews, UCSD](https://cseweb.ucsd.edu/~jmcauley/datasets.html#google_local)) | the live website: index, aspect profiles, snippets | `denver/denver_restaurants.parquet`, `denver/denver_restaurant_reviews.parquet` |

Why both: see [docs/data-and-training.md](../docs/data-and-training.md).

## Licences

- **Yelp Open Dataset**: educational use. Yelp's terms prohibit redistributing the dataset.
- **Google Local Reviews**: released by UC San Diego for academic research. Cite the dataset's papers listed on its page.

For both: no data file is committed, and anything derived from them that still contains review text (parquet files, snippets, the Hugging Face artifact repos) stays private.

## Yelp setup

1. Download the Yelp Open Dataset.
2. Put `yelp_academic_dataset_business.json` and `yelp_academic_dataset_review.json` in this folder.
3. Build the training dataset:

   ```bash
   python scripts/01_build_dataset.py --out artifacts-yelp --city Philadelphia Tampa Indianapolis Nashville Tucson "New Orleans" "Saint Louis" Reno Edmonton Boise
   ```

## Denver setup

1. Get the two Denver files from the team drive.
2. Put them in `data/denver/` with exactly these names:
   - `denver_restaurants.parquet` (one row per place: name, address, coordinates, categories, rating)
   - `denver_restaurant_reviews.parquet` (one row per review: rating, text, time)
3. Build the deployment dataset:

   ```bash
   python scripts/01_build_denver_dataset.py --out artifacts-denver
   ```

   City names come from the address (`..., Aurora, CO 80012`). Google has no price level or dietary attributes, so the website has no budget filter and the dietary filter relies on categories.

Optional: `business_sentiment_score` (CSV, one overall sentiment score per place with 50+ reviews) can be passed to `scripts/04_evaluate.py --sentiment-file` for the metadata baseline. The app itself computes sentiment per aspect from review text and does not need it.
