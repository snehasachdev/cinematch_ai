"""CineMatch AI. Run with: python -m streamlit run app.py"""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="CineMatch AI", page_icon="🎬", layout="wide")

from modules import components as ui
from modules.data_loader import load
from modules.ml_model import train_model
from modules.recommender import by_genres, search, similar, understand

SORRY = ("Sorry, I couldn't understand your preference. "
         "Please enter a valid genre or movie title.")
PER_PAGE = 36
ui.theme()
try:
    movies, info = load()
except (OSError, KeyError, ValueError) as error:
    st.error("Movies are unavailable right now. Please try again later.")
    print(f"Could not load data: {error}")
    st.stop()
matrix, labels = train_model(movies)  # cached: K-Means is not retrained on reruns
movies["cluster"] = labels
GENRES = info["genres"]
state = st.session_state
state.tmdb_down = False
# Keep widget values when the user moves between pages.
for name in ("home_q", "browse_q", "browse_genre", "assistant_text"):
    if name in state:
        state[name] = state[name]
title_of = lambda i: movies.title[i]


def close_detail():
    state.detail = None


def set_page(number):
    state.page_no = number


def detail(movie_id):
    st.button("← Back", on_click=close_detail)
    index = movies.index[movies.movieId == movie_id][0]
    row = next(movies.loc[[index]].itertuples())
    left, right = st.columns([1, 2])
    with left:
        st.markdown(ui.card_html(row, ui.posters([row.tmdbId]).get(row.tmdbId)), unsafe_allow_html=True)
    with right:
        st.title(row.title.replace("$", "\\$"))
        st.write("Genres: " + row.genres.replace("|", ", "))
        st.write(f"Average rating: {row.rating:.2f}/5" if row.rating_count else "No ratings yet")
        st.write(f"Number of ratings: {row.rating_count:,}")
        saved = movie_id in ui.watchlist()
        st.button("Remove from Watchlist" if saved else "Add to Watchlist",
                  on_click=ui.toggle_watch, args=(int(movie_id),))
    st.header("Similar movies")
    frame, notes = similar(movies, matrix, index)
    ui.grid(frame, "detail", notes)


def home():
    st.title("Welcome to CineMatch AI")
    st.subheader("Your Personal Movie Discovery Assistant")
    query = st.text_input("Search for a movie", key="home_q", placeholder="For example: Toy Story")
    if query.strip():
        found = search(movies, query).head(12)
        if found.empty:
            st.warning("No movie title matches that search.")
        else:
            ui.grid(found, "search")
    featured = movies.nlargest(4, "rating_count")
    st.header("Featured Movies")
    ui.grid(featured, "featured", per_row=4)
    st.header("Popular Picks")
    popular = movies[movies.rating_count > 0].sort_values(["score", "movieId"], ascending=[False, True]).head(12)
    ui.grid(popular, "popular")
    st.header("Top Rated Movies")
    ui.grid(movies[movies.rating_count >= info["m"]].nlargest(6, "rating"), "top")
    st.header("Discover by Genre")
    genre = st.selectbox("Choose a genre", GENRES, GENRES.index("Comedy") if "Comedy" in GENRES else 0)
    ui.grid(by_genres(movies, {genre}, n=6), "genre")
    st.header("Recommended for You")
    recent = [i for i in state.get("recent", []) if i in set(movies.movieId)]
    base = movies.index[movies.movieId == recent[0]][0] if recent else featured.index[0]
    st.caption(f"{'Because you viewed' if recent else 'If you like'} {movies.title[base]}")
    frame, notes = similar(movies, matrix, base, 6)
    ui.grid(frame, "recommended", notes)
    if recent:
        st.header("Recently Viewed")
        ui.grid(movies.set_index("movieId", drop=False).loc[recent], "recent")


def assistant():
    st.title("AI Movie Assistant")
    st.write("Tell us a genre or a movie you like.")
    st.caption("Genres: " + ", ".join(GENRES))
    st.text_area("What would you like to watch?", key="assistant_text",
                 placeholder="funny animated movie, not horror")
    if st.button("Find movies"):
        state.asked = state.assistant_text
    if "asked" not in state:
        return
    wanted, excluded, ignored = understand(state.asked)
    found = search(movies, state.asked)
    exact = found[found.exact] if not found.empty else found
    if not exact.empty and (ignored or not wanted):
        frame, notes = similar(movies, matrix, exact.index[0])
    elif wanted:
        frame = by_genres(movies, wanted, excluded)
        notes = {i: "Matches: " + ", ".join(sorted(wanted & set(g.split("|"))))
                 for i, g in frame.genres.items()}
    else:
        st.warning(SORRY)
        return
    if frame.empty:
        st.info("No movies match that combination. Try fewer genres.")
    else:
        ui.grid(frame, "assistant", notes)


def browse():
    st.title("Browse Movies")
    query = st.text_input("Search by title", key="browse_q")
    genre = st.selectbox("Filter by genre", ["All genres"] + GENRES, key="browse_genre")
    if state.get("filters") != (query, genre):
        state.filters, state.page_no = (query, genre), 1
    found = search(movies, query) if query.strip() else movies.sort_values(
        ["rating_count", "movieId"], ascending=[False, True])
    if genre != "All genres":
        found = found[found.genres.map(lambda g: genre in g.split("|")).astype(bool)]
    if found.empty:
        st.info("No movies match. Try another title or genre.")
        return
    pages = (len(found) - 1) // PER_PAGE + 1
    now = min(state.page_no, pages)
    st.write(f"{len(found):,} movies found")
    ui.grid(found.iloc[(now - 1) * PER_PAGE:now * PER_PAGE], "browse")
    st.write(f"Page {now} of {pages}")
    numbers = sorted({1, pages} | set(range(max(1, now - 2), min(pages, now + 2) + 1)))
    cols = st.columns(len(numbers) + 2)
    cols[0].button("Previous", disabled=now == 1, on_click=set_page, args=(now - 1,))
    for col, n in zip(cols[1:-1], numbers):
        col.button(str(n), key=f"p{n}", type="primary" if n == now else "secondary",
                   disabled=n == now, on_click=set_page, args=(n,))
    cols[-1].button("Next", disabled=now == pages, on_click=set_page, args=(now + 1,))


def comparison():
    st.title("Movie Comparison")
    first = st.selectbox("First movie", movies.index, 0, format_func=title_of)
    second = st.selectbox("Second movie", movies.index, 1, format_func=title_of)
    for col, index in zip(st.columns(2), (first, second)):
        with col:
            row = next(movies.loc[[index]].itertuples())
            ui.grid(movies.loc[[index]], f"compare{index}" if first != second else f"compare_{len(state)}_{id(col)}", per_row=1)
            st.table({"Detail": ["Title", "Genres", "Average rating", "Ratings"],
                      "Value": [row.title, row.genres.replace("|", ", "),
                                f"{row.rating:.2f}/5" if row.rating_count else "No ratings",
                                f"{row.rating_count:,}"]})


def surprise():
    st.title("Surprise Me")
    genre = st.selectbox("Genre (optional)", ["Any genre"] + GENRES)
    pool = movies if genre == "Any genre" else movies[movies.genres.map(lambda g: genre in g.split("|"))]
    if state.get("pick_genre") != genre:
        state.pick, state.pick_genre = None, genre
    if st.button("Surprise Me"):
        state.pick = int(pool.sample(1).movieId.iloc[0])
    if state.get("pick"):
        ui.grid(movies[movies.movieId == state.pick], "surprise", per_row=4)


def saved_list():
    st.title("My Watchlist")
    saved = [i for i in ui.watchlist() if i in set(movies.movieId)]
    if not saved:
        st.info("Your watchlist is empty. Open a movie and choose Add to Watchlist.")
        return
    ui.grid(movies.set_index("movieId", drop=False).loc[saved], "watch")
    choice = st.selectbox("Movie to remove", saved,
                          format_func=lambda i: movies.title[movies.movieId == i].iloc[0])
    st.button("Remove from Watchlist", on_click=ui.toggle_watch, args=(choice,))


# Only these pages are registered; st.navigation builds the sidebar from this list.
page = st.navigation([
    st.Page(home, title="Home", icon="🏠", default=True),
    st.Page(assistant, title="AI Movie Assistant", icon="🤖", url_path="assistant"),
    st.Page(browse, title="Browse Movies", icon="🎞️", url_path="browse"),
    st.Page(comparison, title="Movie Comparison", icon="⚖️", url_path="compare"),
    st.Page(surprise, title="Surprise Me", icon="🎲", url_path="surprise"),
    st.Page(saved_list, title="My Watchlist", icon="🔖", url_path="watchlist"),
])
st.logo(str(Path(__file__).parent / "assets" / "logo.svg"), size="large")  # top of sidebar
if state.get("current_page") != page.title:  # leaving a page closes movie details
    state.current_page, state.detail = page.title, None
if state.get("detail"):
    detail(state.detail)
else:
    page.run()
