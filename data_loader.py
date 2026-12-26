"""Load the MovieLens files and compute rating statistics."""
import re
from pathlib import Path
import pandas as pd
import streamlit as st

DATA = Path(__file__).resolve().parent.parent / "data"
NO_GENRE = "(no genres listed)"


def normalise(title):
    """'Matrix, The (1999)' and 'the matrix' both become 'the matrix'."""
    text = re.sub(r"\s*\(\d{4}\)\s*$", "", str(title).strip())
    text = re.sub(r"^(.*), (The|A|An)\b", r"\2 \1", text)
    return " ".join(re.findall(r"\w+", text.casefold()))


@st.cache_data(show_spinner=False)
def load_data(stamp):
    """stamp (file modification times) refreshes the cache when data changes."""
    movies = pd.read_csv(DATA / "movies.csv").fillna({"title": "Unknown", "genres": NO_GENRE})
    ratings = pd.read_csv(DATA / "ratings.csv").dropna(subset=["movieId", "rating"])
    tags = pd.read_csv(DATA / "tags.csv")
    links = pd.read_csv(DATA / "links.csv")[["movieId", "tmdbId"]]
    stats = ratings.groupby("movieId")["rating"].agg(rating="mean", rating_count="count")
    movies = movies.join(stats, on="movieId").merge(links, on="movieId", how="left")
    movies = movies.fillna({"rating": 0.0, "rating_count": 0})
    movies["rating_count"] = movies["rating_count"].astype(int)
    movies["key"] = movies["title"].map(normalise)
    # Weighted rating: (v/(v+m))R + (m/(v+m))C
    C = ratings["rating"].mean()
    v = movies["rating_count"]
    m = v[v > 0].quantile(0.90)
    movies["score"] = v / (v + m) * movies["rating"] + m / (v + m) * C
    genres = sorted({g for cell in movies.genres for g in cell.split("|")} - {NO_GENRE})
    info = {"movies": len(movies), "ratings": len(ratings), "tags": len(tags),
            "genres": genres, "mean": C, "m": m}
    return movies, info


def load():
    stamp = tuple((DATA / f"{n}.csv").stat().st_mtime for n in ("movies", "ratings", "tags", "links"))
    return load_data(stamp)
