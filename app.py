"""Brand Name AI: a beginner-friendly Flask app for generating business names."""

from __future__ import annotations

import json
import os
import random
import re
import sqlite3
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False
DATABASE_PATH = BASE_DIR / "database" / "brand_names.db"
FAVORITE_COLUMNS = "id, name, meaning, description, fit, category, created_at"


def favorites_storage_mode() -> str:
    """Choose Supabase when fully configured; otherwise keep local SQLite mode."""
    url = os.getenv("SUPABASE_URL", "").strip()
    key = (os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY") or "").strip()
    if url and key:
        return "supabase"
    if not url and not key:
        return "sqlite"
    return "misconfigured"


_supabase_client = None
_supabase_client_credentials = None


def get_supabase_client():
    """Create a cached Supabase client using the project's publishable key."""
    global _supabase_client, _supabase_client_credentials
    url = os.getenv("SUPABASE_URL", "").strip()
    key = (os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY") or "").strip()
    if not url or not key:
        raise RuntimeError("Set both SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY to use Supabase storage.")

    credentials = (url, key)
    if _supabase_client is None or _supabase_client_credentials != credentials:
        try:
            from supabase import create_client
        except ImportError as error:
            raise RuntimeError("Install the project requirements to enable Supabase storage.") from error
        _supabase_client = create_client(url, key)
        _supabase_client_credentials = credentials
    return _supabase_client


def get_db_connection() -> sqlite3.Connection:
    """Open a database connection and return rows by column name."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database() -> None:
    """Create the local favourites table when the app is using SQLite."""
    if favorites_storage_mode() != "sqlite":
        return
    with closing(get_db_connection()) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS favorites (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    meaning TEXT NOT NULL,
                    description TEXT NOT NULL,
                    fit TEXT NOT NULL,
                    category TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )


def clean_name(value: str) -> str:
    """Normalize a name so duplicates with different punctuation are removed."""
    return "".join(character for character in value.casefold() if character.isalnum())


def remove_duplicates(names: list[dict], limit: int) -> list[dict]:
    unique_names = []
    seen = set()
    for item in names:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name", "")).strip()
        key = clean_name(name)
        if not name or not key or key in seen:
            continue
        seen.add(key)
        unique_names.append(
            {
                "name": name[:60],
                "meaning": str(item.get("meaning", "A fresh name for a growing idea.")).strip()[:260],
                "description": str(item.get("description", "A distinctive option for your new brand.")).strip()[:260],
                "fit": str(item.get("fit", "Designed around your business details.")).strip()[:260],
            }
        )
        if len(unique_names) == limit:
            break
    return unique_names


CATEGORY_WORDS = {
    "Clothing": ["Thread", "Loom", "Atelier", "Weave", "Form", "Stitch", "Mode", "Cotton"],
    "Restaurant": ["Table", "Savor", "Spoon", "Harvest", "Olive", "Pantry", "Crave", "Feast"],
    "Technology": ["Pixel", "Nexa", "Circuit", "Cloud", "Signal", "Vector", "Logic", "Spark"],
    "Education": ["Learn", "Scholar", "Beacon", "Mind", "Curious", "Sage", "Path", "Bright"],
    "Beauty": ["Aura", "Petal", "Glow", "Bloom", "Velvet", "Lustre", "Serein", "Dew"],
    "Healthcare": ["Care", "Well", "Pulse", "Harbor", "Vital", "Kindred", "Thrive", "Calm"],
    "Electronics": ["Volt", "Signal", "Circuit", "Nova", "Current", "Spark", "Wave", "Amp"],
    "Sports": ["Pace", "Stride", "Peak", "Motion", "Rally", "Sprint", "Summit", "Active"],
    "Other": ["Foundry", "Canvas", "Mosaic", "North", "Origin", "Ever", "Clover", "Wonder"],
}

STYLE_WORDS = {
    "Modern": ["Nova", "Next", "Neo", "Core", "Future", "Urban", "Nexa", "Vanta"],
    "Classic": ["Ever", "Heritage", "Oak", "Legacy", "True", "Cedar", "Golden", "Union"],
    "Premium": ["Luxe", "Noble", "Opal", "Maison", "Velvet", "Aurora", "Pearl", "Monarch"],
    "Creative": ["Mosaic", "Wonder", "Curio", "Canvas", "Alchemy", "Mirth", "Daydream", "Oddbird"],
}


def make_demo_names(details: dict, count: int) -> list[dict]:
    """Return clearly labelled local demo suggestions when no API key is set."""
    category = details["category"]
    style = details["style"]
    category_words = CATEGORY_WORDS.get(category, CATEGORY_WORDS["Other"])
    style_words = STYLE_WORDS.get(style, STYLE_WORDS["Modern"])
    keywords = [word.strip().title() for word in details["keywords"].split(",") if word.strip()]

    pairs = [(prefix, suffix) for prefix in style_words for suffix in category_words]
    random.SystemRandom().shuffle(pairs)
    candidates = []
    for index, (prefix, suffix) in enumerate(pairs):
        if keywords and index % 4 == 0:
            prefix = keywords[(index // 4) % len(keywords)]
        name = f"{prefix} {suffix}"
        candidates.append(
            {
                "name": name,
                "meaning": f"Pairs “{prefix}” with “{suffix}” to suggest {style.lower()} energy and a clear {category.lower()} connection.",
                "description": f"A {style.lower()}-feeling name shaped for a {category.lower()} business.",
                "fit": f"Its category cue makes it easy to connect with your {category.lower()} idea and audience.",
            }
        )
    return remove_duplicates(candidates, count)


def call_ai(details: dict, count: int) -> list[dict]:
    """Call an OpenAI-compatible Chat Completions API using server-side settings."""
    api_key = os.getenv("AI_API_KEY", "").strip()
    if not api_key:
        return make_demo_names(details, count)

    api_url = os.getenv("AI_API_URL", "https://api.openai.com/v1/chat/completions").strip()
    model = os.getenv("AI_MODEL", "gpt-4o-mini").strip()
    prompt = f"""
Create exactly {count} creative, memorable business brand names.
Business category: {details['category']}
Business description: {details['description']}
Keywords: {details['keywords'] or 'None supplied'}
Target audience: {details['audience'] or 'General audience'}
Preferred style: {details['style']}

Make each name distinct, easy to pronounce, and relevant to the details. Avoid repeats.
Return only valid JSON in this shape:
{{"names":[{{"name":"...","meaning":"...","description":"...","fit":"..."}}]}}
Do not make claims about trademark or domain availability.
""".strip()
    payload = {
        "model": model,
        "temperature": 0.9,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "You are a thoughtful brand naming assistant. Follow the requested JSON structure exactly."},
            {"role": "user", "content": prompt},
        ],
    }
    api_request = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(api_request, timeout=35) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        try:
            message = json.loads(detail).get("error", {}).get("message", "")
        except json.JSONDecodeError:
            message = ""
        raise RuntimeError(message or f"The AI service returned HTTP {error.code}.") from error
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        raise RuntimeError("Could not reach the AI service. Check your internet connection and API URL.") from error
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
        raise RuntimeError("The AI service returned an unreadable response. Please try again.") from error

    try:
        content = result["choices"][0]["message"]["content"]
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        parsed = json.loads(content)
        names = parsed.get("names", [])
    except (json.JSONDecodeError, KeyError, IndexError, TypeError, AttributeError) as error:
        raise RuntimeError("The AI service did not return the expected list of brand names.") from error

    names = remove_duplicates(names if isinstance(names, list) else [], count)
    if len(names) < count:
        raise RuntimeError("The AI returned too few unique names. Please try again with different details.")
    return names


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/status")
def api_status():
    configured = bool(os.getenv("AI_API_KEY", "").strip())
    storage_mode = favorites_storage_mode()
    return jsonify(
        {
            "mode": "AI" if configured else "Demo",
            "ai_configured": configured,
            "favorites_storage": "Supabase" if storage_mode == "supabase" else "SQLite" if storage_mode == "sqlite" else "Configuration error",
        }
    )


@app.post("/api/generate")
def generate_names():
    data = request.get_json(silent=True) or {}
    category = str(data.get("category", "")).strip()
    description = str(data.get("description", "")).strip()
    if not category or not description:
        return jsonify({"error": "Choose a category and describe your business to generate names."}), 400
    if len(description) > 600 or len(str(data.get("keywords", ""))) > 220 or len(str(data.get("audience", ""))) > 180:
        return jsonify({"error": "Please shorten your details and try again."}), 400

    try:
        count = max(5, min(10, int(data.get("count", 6))))
    except (TypeError, ValueError):
        count = 6
    details = {
        "category": category[:40],
        "description": description,
        "keywords": str(data.get("keywords", "")).strip(),
        "audience": str(data.get("audience", "")).strip(),
        "style": str(data.get("style", "Modern")).strip()[:30],
    }
    try:
        names = call_ai(details, count)
    except RuntimeError as error:
        return jsonify({"error": str(error)}), 502
    if len(names) < 5:
        return jsonify({"error": "Could not generate enough unique names. Please try again."}), 502
    return jsonify({"names": names, "mode": "AI" if os.getenv("AI_API_KEY", "").strip() else "Demo"})


@app.get("/api/favorites")
def list_favorites():
    try:
        if favorites_storage_mode() == "misconfigured":
            raise RuntimeError("Set both SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY, or remove both to use SQLite.")
        if favorites_storage_mode() == "supabase":
            response = (
                get_supabase_client()
                .table("favorites")
                .select(FAVORITE_COLUMNS)
                .order("id", desc=True)
                .execute()
            )
            rows = response.data or []
        else:
            with closing(get_db_connection()) as connection:
                rows = connection.execute(
                    f"SELECT {FAVORITE_COLUMNS} FROM favorites ORDER BY id DESC"
                ).fetchall()
    except Exception:
        return jsonify({"error": "Could not load saved names. Check the Supabase settings and run database/supabase_schema.sql, or use local SQLite."}), 503
    return jsonify({"favorites": [dict(row) for row in rows]})


@app.post("/api/favorites")
def add_favorite():
    item = request.get_json(silent=True) or {}
    required = ("name", "meaning", "description", "fit", "category")
    if any(not str(item.get(key, "")).strip() for key in required):
        return jsonify({"error": "This suggestion is missing information and could not be saved."}), 400
    try:
        if favorites_storage_mode() == "misconfigured":
            raise RuntimeError("Set both SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY, or remove both to use SQLite.")
        values = {key: str(item[key]).strip()[:260] for key in required}
        if favorites_storage_mode() == "supabase":
            response = (
                get_supabase_client()
                .table("favorites")
                .insert(values)
                .select(FAVORITE_COLUMNS)
                .execute()
            )
            row = (response.data or [None])[0]
            if row is None:
                raise RuntimeError("Supabase did not return the saved name.")
        else:
            with closing(get_db_connection()) as connection:
                with connection:
                    cursor = connection.execute(
                        """INSERT INTO favorites (name, meaning, description, fit, category)
                           VALUES (?, ?, ?, ?, ?)""",
                        tuple(values[key] for key in required),
                    )
                row = connection.execute(
                    f"SELECT {FAVORITE_COLUMNS} FROM favorites WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
    except sqlite3.IntegrityError:
        return jsonify({"error": "That name is already in your saved list."}), 409
    except Exception as error:
        if getattr(error, "code", None) == "23505" or "duplicate key" in str(error).lower():
            return jsonify({"error": "That name is already in your saved list."}), 409
        return jsonify({"error": "Could not save this name. Check the Supabase settings and database schema."}), 503
    return jsonify({"favorite": dict(row)}), 201


@app.delete("/api/favorites/<int:favorite_id>")
def delete_favorite(favorite_id: int):
    try:
        if favorites_storage_mode() == "misconfigured":
            raise RuntimeError("Set both SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY, or remove both to use SQLite.")
        if favorites_storage_mode() == "supabase":
            response = (
                get_supabase_client()
                .table("favorites")
                .delete()
                .eq("id", favorite_id)
                .select("id")
                .execute()
            )
            deleted = bool(response.data)
        else:
            with closing(get_db_connection()) as connection:
                with connection:
                    cursor = connection.execute("DELETE FROM favorites WHERE id = ?", (favorite_id,))
            deleted = cursor.rowcount > 0
    except Exception:
        return jsonify({"error": "Could not remove this name. Check the Supabase settings and database schema."}), 503
    if not deleted:
        return jsonify({"error": "Saved name not found."}), 404
    return jsonify({"message": "Saved name removed."})


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "That app route was not found."}), 404
    return render_template("index.html"), 404


initialize_database()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
