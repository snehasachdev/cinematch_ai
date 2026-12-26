"""TF-IDF features and K-Means (unsupervised) clustering."""
import streamlit as st
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from modules.data_loader import NO_GENRE


@st.cache_resource(show_spinner=False)
def train_model(movies):
    genres = (movies["genres"].replace(NO_GENRE, "")
              .str.replace("-", "", regex=False).str.replace("|", " ", regex=False))
    text = movies["key"] + " " + genres.str.lower()
    matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit_transform(text)
    labels = KMeans(n_clusters=12, random_state=42, n_init=10).fit_predict(matrix)
    return matrix, labels + 1


