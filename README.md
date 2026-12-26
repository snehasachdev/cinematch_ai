# CineMatch AI — Your Personal Movie Discovery Assistant

## Run it in PyCharm
1. Extract the ZIP and open the `CineMatch_AI` folder. In Settings → Python Interpreter, add a new virtual environment.
2. In the PyCharm terminal:

       python -m pip install -r requirements.txt
       python -m streamlit run app.py

## Posters (optional)
Copy `.streamlit/secrets.toml` to `.streamlit/secrets.toml` and paste your TMDB
API key (or read access token). Never share that file. Without a key the app shows placeholders.

## Structure
`app.py` pages, `modules/` (data_loader, ml_model, recommender, components), `data/` MovieLens files.

## Pages
Home, AI Movie Assistant, Browse Movies, Movie Comparison, Surprise Me, My Watchlist (saved in `data/watchlist.json`).

## Machine learning (for evaluators, not shown in the website)
- TF-IDF on movie titles and genres (`modules/ml_model.py`).
- K-Means, unsupervised: 12 clusters, `random_state=42`, `n_init=10`.
- Cosine similarity with a small same-cluster bonus (`modules/recommender.py`).
- Popular Picks: (v/(v+m))R + (m/(v+m))C, m = 90th percentile of rating counts (`modules/data_loader.py`).
- Ratings are not K-Means training data. No plots are used and no accuracy is claimed.
- The assistant is rule-based (genres, aliases, exact titles), not generative AI.
