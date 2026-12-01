# Data and training design

**Train on a large public dataset, deploy on local data.**

| Stage | Data | Why |
| --- | --- | --- |
| Fine-tune the embedding model (`notebooks/finetune.ipynb`) | Yelp, 10 cities (~650k reviews) | A recognised benchmark with rich categories; many cities teach the model how people write about restaurants in general, not one city's vocabulary. |
| Build the live index and aspect profiles (scripts 02, 03) | Denver metro Google Maps reviews (5,628 restaurants after cleaning) | Our users and our university are in Denver. The size fits the free API host (512 MB). |
| Evaluate (`scripts/04_evaluate.py`) | both | Yelp results are comparable with other work; Denver results describe what users get. |

The two sources are never mixed in one index: their star scales differ (Google ratings skew higher), their category names differ, and only Yelp has price levels.

## Choosing the model

The model that ends up in the live index is chosen by measurement, on the deployment data:

1. Build the Denver aspect profiles once (script 02; the embedding model does not affect them).
2. For each candidate model, build the Denver index (script 03), export it (script 06) and evaluate it (script 04, `--model-name ...`):
   - MiniLM fine-tuned on Yelp Philadelphia (v1)
   - MiniLM fine-tuned on Yelp, 10 cities (v2)
   - optional: MiniLM fine-tuned on Denver itself (a local upper bound)
3. Keep the model with the best **within-city Recall@10** on Denver, then compare its test-query results with both baselines.

## Reading the recall numbers

- **Within city** ranks each held-out review only against restaurants in its own city, as the app does. Use it to compare datasets and models.
- **All restaurants** grows harder with every restaurant added: the same chain appears in many cities with near-identical reviews. A lower number on a bigger index does not mean a weaker model.
- **Random** is k divided by the number of candidates.
- **Metadata baseline** embeds "name - categories" instead of review text; the gap to our model is what reading the reviews adds.
