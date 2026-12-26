"""Theme, TMDB posters, movie cards and the watchlist."""
import html
import json
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import requests
import streamlit as st
from modules.data_loader import DATA, NO_GENRE

WATCHFILE = DATA / "watchlist.json"


def theme():
    st.markdown("""<style>
.stApp, [data-testid="stHeader"] {background:#26364D; color:#FFF}
[data-testid="stSidebar"] {background:#344967}
.block-container {padding-top:4rem; max-width:1350px}
h1,h2,h3 {color:#F4C66A !important}
h1 {font-size:clamp(2rem,5vw,3.2rem) !important}
p, label, li {color:#FFF; font-size:1.05rem}
[data-testid="stCaptionContainer"] p {color:#E2EAF5 !important}
[data-testid="stSidebar"] [role="radiogroup"] label {padding:.45rem .2rem}
[data-testid="stSidebar"] [role="radiogroup"] p {font-size:1.2rem; font-weight:600}
input, [data-baseweb="select"] > div, [data-baseweb="textarea"] textarea {color:#FFF !important}
input::placeholder, textarea::placeholder {color:#DCE8F5 !important; opacity:1}
.stButton button {background:#F4C66A; border:0; min-height:3rem; width:100%}
.stButton button p {color:#26364D; font-weight:700; font-size:1.1rem}
.stButton button:hover {background:#FFDA91}
.grid {display:grid; grid-template-columns:repeat(auto-fill,minmax(min(100%,210px),1fr)); gap:1.2rem; margin:1rem 0}
.card {background:#344967; border:1px solid #5A729A; border-radius:14px; padding:.8rem}
.poster {aspect-ratio:2/3; width:100%; object-fit:cover; border-radius:10px}
.empty {display:flex; align-items:center; justify-content:center; text-align:center;
        border:2px dashed #DCE8F5; color:#DCE8F5}
.card b {display:block; font-size:1.15rem; margin:.7rem 0 .3rem; color:#FFF}
.card span {display:block; color:#E2EAF5; margin-top:.25rem}
.card .gold {color:#F4C66A; font-weight:600}
.card b,.card .g {display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; min-height:2.8em}
.card {transition:border-color .2s} .card:hover {border-color:#E87575}
[data-testid="stSidebarNav"] span {color:#FFF; font-size:1.15rem}
[data-testid="stColumn"] {min-width:145px}
[data-testid="stHorizontalBlock"] {flex-wrap:wrap}
</style>""", unsafe_allow_html=True)


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_poster(tmdb_id, key):
    params, headers = {}, {}
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"
    else:
        params["api_key"] = key
    response = requests.get(f"https://api.themoviedb.org/3/movie/{tmdb_id}",
                            params=params, headers=headers, timeout=5)
    if response.status_code == 404:
        return None
    response.raise_for_status()  # errors are raised, so they are not cached
    path = response.json().get("poster_path")
    return f"https://image.tmdb.org/t/p/w500{path}" if path else None


def posters(ids):
    """Return {tmdbId: url}; API errors give placeholders, never a crash."""
    try:
        key = str(st.secrets.get("TMDB_API_KEY", "")).strip()
    except Exception:
        key = ""
    ids = [int(i) for i in ids if pd.notna(i)]
    if not key or key.startswith("PASTE_") or st.session_state.get("tmdb_down"):
        return {}
    def one(i):
        try:
            return i, fetch_poster(i, key), False
        except (requests.RequestException, ValueError):
            return i, None, True
    urls = {}
    for start in range(0, len(ids), 6):
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(one, ids[start:start + 6]))
        urls.update({i: url for i, url, _ in results})
        if all(failed for _, _, failed in results):
            st.session_state.tmdb_down = True
            break
    return urls


def watchlist():
    try:
        return [int(i) for i in json.loads(WATCHFILE.read_text())]
    except (OSError, ValueError, TypeError):
        return []


def toggle_watch(movie_id):
    saved = watchlist()
    saved.remove(movie_id) if movie_id in saved else saved.append(movie_id)
    try:
        WATCHFILE.write_text(json.dumps(saved))
    except OSError:
        st.toast("Could not save the watchlist.")


def open_movie(movie_id):
    st.session_state.detail = movie_id
    recent = st.session_state.get("recent", [])
    st.session_state.recent = [movie_id] + [i for i in recent if i != movie_id][:5]


def card_html(row, url):
    image = (f'<img class="poster" src="{url}" alt="Movie poster">' if url
             else '<div class="poster empty">🎬<br>Poster unavailable</div>')
    rating = (f"⭐ {row.rating:.1f}/5 ({row.rating_count:,})" if row.rating_count else "No ratings yet")
    title = html.escape(row.title).replace("$", "&#36;")
    genres = "Genre not listed" if row.genres == NO_GENRE else row.genres.replace("|", ", ")
    return (f'<div class="card">{image}<b>{title}</b><span class="g">{genres}</span>'
            f'<span class="gold">{rating}</span></div>')


def grid(frame, section, notes=None, per_row=6):
    urls = posters(frame.tmdbId)
    rows = list(frame.itertuples())
    for start in range(0, len(rows), per_row):
        for col, row in zip(st.columns(per_row), rows[start:start + per_row]):
            with col:
                st.markdown(card_html(row, urls.get(row.tmdbId)), unsafe_allow_html=True)
                if notes:
                    st.caption(notes[row.Index])
                st.button("View details", key=f"{section}_{row.movieId}",
                          on_click=open_movie, args=(int(row.movieId),))
