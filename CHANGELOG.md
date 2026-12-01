# Changelog

## 2.0.0 — Denver metro

- The live site now covers the Denver metro area (12 cities in the search
  form, 5,628 restaurants) from Google Maps reviews, built with the new
  `scripts/01_build_denver_dataset.py`.
- The embedding model is fine-tuned on Yelp reviews from 10 cities;
  `01_build_dataset.py` accepts several cities and merges city-name variants.
- Evaluation reports Recall@k within each city and over the whole index, and
  adds a metadata baseline (name + categories) next to the popularity one.
- ONNX encoding runs in batches; the ONNX export no longer needs optimum;
  the fine-tuning notebook runs on the standard python3 kernel.
- The budget filter is removed (Google Maps data has no price level).

## 1.0.0 — first public release

- Natural-language restaurant search over Yelp Open Dataset reviews.
- Aspect-based sentiment for food, service, ambience, price, noise, wait
  time and dietary options.
- Fine-tuned sentence-transformer (all-MiniLM-L6-v2) with a FAISS index;
  ONNX query encoding in the API.
- Hybrid ranking: semantic match + aspect fit + weighted rating, compared
  against a popularity baseline.
- LLM summaries with an 8-second budget and template fallback.
- FastAPI backend (recommend, restaurant detail, feedback, health) with
  input limits and rate limiting.
- Next.js frontend: search, results and detail pages; feedback buttons.
- CI on every pull request; Docker images; deployment on Vercel + Render.
