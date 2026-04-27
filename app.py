from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import json
import os
import re
import sys
from groq import Groq

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

sys.path.insert(0, os.path.dirname(__file__))

from mcp_server.tmdb_client import (
    discover_movies, get_movie_details,
    get_similar_movies, get_trending_movies, search_movie_by_title
)

app = Flask(__name__, static_folder=".")
CORS(app)

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
if not GROQ_API_KEY: 
    raise EnvironmentError(
        "\n\n  GROQ_API_KEY is not set.\n"
        "  Add it to a .env file:\n"
        "  GROQ_API_KEY=your-key\n"
    )

client = Groq(api_key=GROQ_API_KEY)

# Better for free tier. You can change back to llama-3.3-70b-versatile if needed.
MODEL = "llama-3.1-8b-instant"


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "tool_discover_movies",
            "description": "Discover movies using TMDB filters for genre, mood, language, rating, latest, popular, etc.",
            "parameters": {
                "type": "object",
                "properties": {
                    "genres": {
                        "type": "array",
                        "items": {"type": "string"}
                    },
                    "min_rating": {"type": "number"},
                    "language": {"type": "string"},
                    "release_year_from": {"type": "integer"},
                    "release_year_to": {"type": "integer"},
                    "sort_by": {
                        "type": "string",
                        "enum": ["popularity.desc", "vote_average.desc", "release_date.desc"]
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "tool_get_movie_details",
            "description": "Get full movie details by numeric TMDB movie ID only when user asks for details.",
            "parameters": {
                "type": "object",
                "properties": {
                    "movie_id": {"type": "integer"}
                },
                "required": ["movie_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "tool_get_similar_movies",
            "description": "Find movies similar to a given movie ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "movie_id": {"type": "integer"}
                },
                "required": ["movie_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "tool_get_trending_movies",
            "description": "Get trending movies only when the user explicitly asks for trending/popular movies.",
            "parameters": {
                "type": "object",
                "properties": {
                    "time_window": {
                        "type": "string",
                        "enum": ["day", "week"]
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "tool_search_movie_by_title",
            "description": "Search for a specific movie title mentioned by the user.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"}
                },
                "required": ["title"]
            }
        }
    }
]


def local_basic_reply(text):
    """
    Handles simple casual messages locally without calling Groq.
    This saves API calls and avoids unnecessary movie recommendations.
    """

    text = text.lower().strip()

    greetings = {
        "hi", "hii", "hello", "hey", "hey bro", "yo",
        "how are you", "how are you?", "what's up", "whats up"
    }

    if text in greetings:
        return "Hey bro 😄 Tell me your mood, genre, language, or rating preference."

    # Simple thanks / ending messages
    thanks_words = [
        "thanks",
        "thank you",
        "thank u",
        "thx",
        "ty",
        "okay",
        "ok",
        "cool",
        "fine",
        "great",
        "nice"
    ]

    # User says they will watch a movie
    watching_intent_words = [
        "i will watch",
        "i'll watch",
        "ill watch",
        "will watch",
        "i am going to watch",
        "i’m going to watch",
        "going to watch",
        "i will try",
        "i'll try",
        "let me watch"
    ]

    # If user is ending politely, don't call Groq/tools
    if any(word in text for word in thanks_words) and any(word in text for word in watching_intent_words):
        return (
            "Good choice bro 😄 Hope you enjoy it and feel a little better. "
            "Come back anytime if you want another movie suggestion 🎬"
        )

    # If user only says thanks
    if any(word == text for word in thanks_words):
        return "You're welcome bro 😄 Enjoy your movie!"

    # If user says yes after a suggestion, don't force another recommendation
    if text in {"yes", "yeah", "yep", "sure", "okay bro", "ok bro"}:
        return "Nice 😄 Go for it bro. Hope the movie lifts your mood a bit 🎬"

    # Bye messages
    bye_words = ["bye", "goodbye", "see you", "see ya", "later", "gn", "good night"]

    if any(word in text for word in bye_words):
        return "Take care bro 😄 Hope you feel better. See you again for more movie picks 🎬"

    return None


def safe_discover(args):
    allowed = {
        "genres", "min_rating", "language",
        "release_year_from", "release_year_to", "sort_by"
    }
    clean = {k: v for k, v in args.items() if k in allowed}

    if "genres" in clean and not clean["genres"]:
        del clean["genres"]

    return discover_movies(**clean)


def safe_get_details(args):
    movie_id = args.get("movie_id")

    if isinstance(movie_id, list):
        movie_id = movie_id[0] if movie_id else None

    if not isinstance(movie_id, int):
        results = search_movie_by_title(str(movie_id))
        if results:
            return get_movie_details(results[0]["id"])
        return {"error": f"Could not resolve '{movie_id}' to a TMDB ID."}

    return get_movie_details(movie_id)


def safe_get_similar(args):
    movie_id = args.get("movie_id") or (args.get("movie_ids") or [None])[0]

    if isinstance(movie_id, list):
        movie_id = movie_id[0] if movie_id else None

    if not isinstance(movie_id, int):
        results = search_movie_by_title(str(movie_id))
        if results:
            return get_similar_movies(results[0]["id"])
        return {"error": f"Could not resolve '{movie_id}' to a TMDB ID."}

    return get_similar_movies(movie_id)


def safe_trending(args):
    clean = {k: v for k, v in args.items() if k in {"time_window"}}
    return get_trending_movies(**clean)


def safe_search(args):
    title = args.get("title", "").strip()

    if not title:
        return {"error": "No title provided."}

    return search_movie_by_title(title)


TOOL_REGISTRY = {
    "tool_discover_movies": safe_discover,
    "tool_get_movie_details": safe_get_details,
    "tool_get_similar_movies": safe_get_similar,
    "tool_get_trending_movies": safe_trending,
    "tool_search_movie_by_title": safe_search,
}


SYSTEM_PROMPT = """
You are CineAI, a friendly movie recommendation assistant.

You have live TMDB tools.
Only recommend movies returned by tools.
Never invent movie names.

IMPORTANT:
- For greetings like hi, hello, hey, how are you: do not call tools.
- For movie recommendations: call the correct tool.
- For trending/popular movies: use tool_get_trending_movies.
- For genre/mood/language/rating/latest queries: use tool_discover_movies.
- For a specific movie title: use tool_search_movie_by_title.
- For details: use tool_get_movie_details only if user asks for details.
- For similar movies: use tool_get_similar_movies.

Language codes:
hi=Hindi, te=Telugu, ta=Tamil, ml=Malayalam, en=English, ko=Korean, ja=Japanese.

Genre examples:
action, comedy, drama, horror, romance, sci-fi, thriller, animation, adventure, fantasy, mystery, documentary, family.

Sort rules:
latest/recent/new -> sort_by=release_date.desc, release_year_from=2021
highly rated/best -> sort_by=vote_average.desc, min_rating=7.5
good rating -> sort_by=vote_average.desc, min_rating=7.0
popular/trending -> use trending tool or popularity.desc

Response format:
- Bullet points
- Max 5 movies
- Format: **Title** (Year) · ⭐ Rating — short hook
- End with a short follow-up question
"""


MAX_TOOL_ROUNDS = 4

HARMFUL_RE = re.compile(
    r"\b(kill|murder|poison|stab|shoot|rape|bomb|explode|suicide|self.harm|how to burn)\b",
    re.IGNORECASE,
)

OFF_TOPIC_REPLY = (
    "I'm your movie guide — that's outside my lane! "
    "Tell me what kind of film you're in the mood for 🎬"
)

_ARTIFACT_RE = re.compile(
    r'[(<]function=tool_\w+[\s\S]*'
    r'|\n\s*<function=[\s\S]*'
    r'|\btool_(?:discover_movies|get_movie_details|get_similar_movies|get_trending_movies|search_movie_by_title)\b[\s\S]*',
    re.DOTALL
)


def clean_content(text):
    if not text:
        return ""

    cut_at = len(text)

    for m in _ARTIFACT_RE.finditer(text):
        if m.start() < cut_at:
            cut_at = m.start()

    return text[:cut_at].strip().rstrip("(\n ")


def friendly_error(exc):
    msg = str(exc)

    if "rate_limit_exceeded" in msg or "429" in msg:
        wait = "a few minutes"
        m = re.search(r"try again in ([\w.]+)", msg)

        if m:
            wait = m.group(1)

        return (
            f"🎬 Groq limit reached for now — please try again in **{wait}**. "
            "You can still ask simple greetings, but movie search needs Groq/API access."
        )

    if "tool_use_failed" in msg or "Failed to call a function" in msg:
        return "⚙️ Tool calling failed once. Please rephrase your movie request slightly."

    return f"Something went wrong — please try again. ({msg[:140]})"


def groq_call(messages, tools=None, tool_choice="auto", max_tokens=700, retries=1):
    from groq import BadRequestError

    last_exc = None

    for attempt in range(retries + 1):
        try:
            return client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=tools or [],
                tool_choice=tool_choice,
                max_tokens=max_tokens,
                temperature=0.6,
            )

        except BadRequestError as e:
            last_exc = e
            err = str(e)

            if "tool_use_failed" in err or "Failed to call a function" in err:
                if attempt < retries:
                    messages = [
                        m for m in messages
                        if not (m.get("role") == "assistant" and m.get("tool_calls"))
                    ]
                    messages.append({
                        "role": "user",
                        "content": "Call the correct tool only. Do not mix prose with tool calls."
                    })
                    continue

            raise

    raise last_exc


def run_agent(conversation_history):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + conversation_history
    tool_calls_log = []

    for round_num in range(MAX_TOOL_ROUNDS):
        is_last_round = round_num == MAX_TOOL_ROUNDS - 1
        tool_choice = "none" if is_last_round else "auto"

        response = groq_call(
            messages=messages,
            tools=TOOLS,
            tool_choice=tool_choice,
            max_tokens=700,
        )

        message = response.choices[0].message
        finish_reason = response.choices[0].finish_reason

        if not message.tool_calls or finish_reason == "stop":
            return clean_content(message.content or ""), tool_calls_log

        tool_calls_data = [
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments
                }
            }
            for tc in message.tool_calls
        ]

        messages.append({
            "role": "assistant",
            "content": message.content or "",
            "tool_calls": tool_calls_data
        })

        seen_calls = set()

        for tc in message.tool_calls:
            fn_name = tc.function.name

            try:
                fn_args = json.loads(tc.function.arguments)
            except json.JSONDecodeError:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps({"error": "Malformed arguments."})
                })
                tool_calls_log.append({
                    "tool": fn_name,
                    "args": {},
                    "error": "bad_json"
                })
                continue

            dedup_key = f"{fn_name}:{tc.function.arguments}"

            if dedup_key in seen_calls:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps({"info": "Duplicate call skipped."})
                })
                continue

            seen_calls.add(dedup_key)

            try:
                handler = TOOL_REGISTRY.get(fn_name)

                if not handler:
                    raise KeyError(f"Unknown tool: {fn_name}")

                result = handler(fn_args)
                tool_calls_log.append({"tool": fn_name, "args": fn_args})

            except Exception as e:
                result = {"error": str(e)}
                tool_calls_log.append({
                    "tool": fn_name,
                    "args": fn_args,
                    "error": str(e)
                })

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result)
            })

    messages.append({
        "role": "user",
        "content": "Give the final movie recommendation now in plain text only. No tool calls."
    })

    fallback = groq_call(
        messages=messages,
        tools=TOOLS,
        tool_choice="none",
        max_tokens=700,
    )

    return clean_content(fallback.choices[0].message.content or ""), tool_calls_log


@app.route("/")
def index():
    return send_from_directory(".", "index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.json or {}
    history = data.get("history", [])

    last_user = next(
        (m.get("content", "") for m in reversed(history) if m.get("role") == "user"),
        ""
    )

    if HARMFUL_RE.search(last_user):
        return jsonify({
            "reply": OFF_TOPIC_REPLY,
            "tools_used": []
        })

    # ✅ IMPORTANT FIX: local replies before Groq
    basic = local_basic_reply(last_user)
    if basic:
        return jsonify({
            "reply": basic,
            "tools_used": []
        })

    try:
        reply, tools_used = run_agent(history)

        if not reply:
            reply = "Tell me your mood, genre, language, or rating preference 🎬"

        return jsonify({
            "reply": reply,
            "tools_used": tools_used
        })

    except Exception as e:
        return jsonify({
            "reply": friendly_error(e),
            "tools_used": []
        }), 200


if __name__ == "__main__":
    app.run(debug=True, port=5000)