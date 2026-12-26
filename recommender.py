"""Search, rule-based preference parsing and recommendations."""
import re
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from modules.data_loader import NO_GENRE, normalise

ALIASES = {g.lower(): g for g in [
    "Action", "Adventure", "Animation", "Children", "Comedy", "Crime", "Documentary",
    "Drama", "Fantasy", "Film-Noir", "Horror", "IMAX", "Musical", "Mystery", "Romance",
    "Sci-Fi", "Thriller", "War", "Western"]}
for genre, words in {
    "Comedy": "comedies funny hilarious laugh", "Horror": "scary frightening",
    "Romance": "romantic love", "Animation": "animated cartoon cartoons",
    "Sci-Fi": "scifi space", "Thriller": "thrillers thrilling suspense",
    "Drama": "dramas emotional", "Children": "kids family",
    "Documentary": "documentaries", "Musical": "musicals", "Western": "westerns",
    "Mystery": "mysteries", "Adventure": "adventures", "Film-Noir": "noir",
}.items():
    ALIASES.update(dict.fromkeys(words.split(), genre))
FILLER = set("i im want wanna like need some a an the movie movies film films to watch "
             "something show me give and or with please am in mood for very really".split())


def understand(text):
    """Return (wanted genres, excluded genres, ignored words)."""
    text = re.sub(r"science[\s-]+fiction|sci[\s-]+fi", "scifi", text.lower())
    text = re.sub(r"film[\s-]+noir", "noir", text)
    wanted, excluded, ignored, negate = set(), set(), [], False
    for word in re.findall(r"\w+", text):
        if word in ("no", "not", "without"):
            negate = True
        elif word in ALIASES:
            (excluded if negate else wanted).add(ALIASES[word])
            negate = False
        elif word not in FILLER:
            ignored.append(word)
            negate = False
    return wanted - excluded, excluded, ignored


def genre_set(row_genres):
    return set(row_genres.split("|")) - {NO_GENRE}


def similar(movies, matrix, index, n=12):
    """Cosine similarity, plus a small bonus for sharing the K-Means cluster."""
    cos = pd.Series(cosine_similarity(matrix[index], matrix).ravel(), index=movies.index)
    same = movies.cluster == movies.cluster[index]
    best = (cos + 0.05 * same).drop(index).nlargest(n).index
    mine, notes = genre_set(movies.genres[index]), {}
    for i in best:
        shared = sorted(mine & genre_set(movies.genres[i]))
        notes[i] = "Also " + ", ".join(shared[:3]) if shared else "You might also like this"
    return movies.loc[best], notes


def by_genres(movies, wanted, excluded=frozenset(), n=12):
    sets = movies.genres.map(genre_set)
    pool = movies.assign(hits=sets.map(lambda s: len(s & wanted)))
    pool = pool[(pool.hits > 0) & sets.map(lambda s: not s & excluded)]
    return pool.sort_values(["hits", "score"], ascending=False).head(n)


def search(movies, query):
    key = normalise(query)
    if not key:
        return movies.iloc[0:0]
    found = movies[movies.key.str.contains(key, regex=False)
                   | movies.title.str.contains(query.strip(), case=False, regex=False)]
    exact = (found.key == key) | (found.title.str.casefold() == query.strip().casefold())
    return found.assign(exact=exact).sort_values(["exact", "rating_count"], ascending=False)


