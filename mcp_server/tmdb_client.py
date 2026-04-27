import requests

API_KEY = "d7accaf2181235b9383c4d9e8b9f3c94"
BASE_URL = "https://api.themoviedb.org/3"

GENRE_MAP = {
    "action": 28, "comedy": 35, "drama": 18, "horror": 27,
    "romance": 10749, "sci-fi": 878, "thriller": 53,
    "animation": 16, "adventure": 12, "fantasy": 14,
    "mystery": 9648, "documentary": 99, "family": 10751
}

def discover_movies(genres=None, min_rating=6.0, language="en",
                    release_year_from=None, release_year_to=None,
                    sort_by="popularity.desc", page=1):
    genre_ids = []
    if genres:
        for g in genres:
            gid = GENRE_MAP.get(g.lower())
            if gid:
                genre_ids.append(str(gid))

    params = {
        "api_key": API_KEY,
        "language": "en-US",
        "sort_by": sort_by,
        "include_adult": "false",
        "vote_average.gte": min_rating,
        "vote_count.gte": 50,
        "with_original_language": language,
        "page": page,
    }
    if genre_ids:
        params["with_genres"] = ",".join(genre_ids)
    if release_year_from:
        params["primary_release_date.gte"] = f"{release_year_from}-01-01"
    if release_year_to:
        params["primary_release_date.lte"] = f"{release_year_to}-12-31"

    r = requests.get(f"{BASE_URL}/discover/movie", params=params, timeout=10)
    r.raise_for_status()
    results = r.json().get("results", [])[:8]

    return [
        {
            "id": m["id"],
            "title": m.get("title"),
            "rating": m.get("vote_average"),
            "release_date": m.get("release_date"),
            "overview": m.get("overview"),
            "genre_ids": m.get("genre_ids", [])
        }
        for m in results
    ]


def get_movie_details(movie_id: int):
    r = requests.get(f"{BASE_URL}/movie/{movie_id}",
                     params={"api_key": API_KEY, "language": "en-US"}, timeout=10)
    r.raise_for_status()
    m = r.json()
    return {
        "id": m["id"],
        "title": m.get("title"),
        "tagline": m.get("tagline"),
        "rating": m.get("vote_average"),
        "runtime": m.get("runtime"),
        "genres": [g["name"] for g in m.get("genres", [])],
        "overview": m.get("overview"),
        "release_date": m.get("release_date"),
        "budget": m.get("budget"),
        "revenue": m.get("revenue"),
        "homepage": m.get("homepage"),
    }


def get_similar_movies(movie_id: int):
    r = requests.get(f"{BASE_URL}/movie/{movie_id}/similar",
                     params={"api_key": API_KEY, "language": "en-US"}, timeout=10)
    r.raise_for_status()
    results = r.json().get("results", [])[:6]
    return [
        {
            "id": m["id"],
            "title": m.get("title"),
            "rating": m.get("vote_average"),
            "overview": m.get("overview"),
            "release_date": m.get("release_date"),
        }
        for m in results
    ]


def get_trending_movies(time_window="week"):
    r = requests.get(f"{BASE_URL}/trending/movie/{time_window}",
                     params={"api_key": API_KEY}, timeout=10)
    r.raise_for_status()
    results = r.json().get("results", [])[:8]
    return [
        {
            "id": m["id"],
            "title": m.get("title"),
            "rating": m.get("vote_average"),
            "overview": m.get("overview"),
            "release_date": m.get("release_date"),
        }
        for m in results
    ]


def search_movie_by_title(title: str):
    r = requests.get(f"{BASE_URL}/search/movie",
                     params={"api_key": API_KEY, "query": title, "language": "en-US"}, timeout=10)
    r.raise_for_status()
    results = r.json().get("results", [])[:5]
    return [
        {
            "id": m["id"],
            "title": m.get("title"),
            "rating": m.get("vote_average"),
            "overview": m.get("overview"),
            "release_date": m.get("release_date"),
        }
        for m in results
    ]