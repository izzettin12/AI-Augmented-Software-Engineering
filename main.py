"""Recipe Box — starter app for Week 8.

A tiny FastAPI service for recipes and tags, with a static frontend. Use it as the
playground for concurrent multi-agent work and a generator-critic loop.

Run:
    pip install -r requirements.txt
    uvicorn main:app --reload
    # open http://localhost:8000/
Test:
    pytest
"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

BASE = Path(__file__).parent
DB_PATH = BASE / "recipes.db"

app = FastAPI(title="Recipe Box")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_db()) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS recipes (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                ingredients TEXT NOT NULL,  -- JSON list of strings
                tags        TEXT NOT NULL   -- JSON list of strings
            )"""
        )
        conn.commit()


init_db()


class RecipeIn(BaseModel):
    title: str
    ingredients: list[str] = []
    tags: list[str] = []


def _row_to_recipe(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": json.loads(row["ingredients"]),
        "tags": json.loads(row["tags"]),
    }


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")


@app.post("/recipes")
def create_recipe(recipe: RecipeIn):
    with closing(get_db()) as conn:
        cur = conn.execute(
            "INSERT INTO recipes (title, ingredients, tags) VALUES (?, ?, ?)",
            (recipe.title, json.dumps(recipe.ingredients), json.dumps(recipe.tags)),
        )
        conn.commit()
        rid = cur.lastrowid
    return {"id": rid, **recipe.model_dump()}


@app.get("/recipes")
def list_recipes(tag: str | None = None):
    with closing(get_db()) as conn:
        rows = conn.execute("SELECT * FROM recipes ORDER BY id").fetchall()
    recipes = [_row_to_recipe(r) for r in rows]
    if tag is None:
        return recipes
    wanted = tag.strip().casefold()
    if not wanted:
        raise HTTPException(status_code=422, detail="tag must not be blank")
    return [r for r in recipes if any(t.strip().casefold() == wanted for t in r["tags"])]


@app.get("/recipes/{recipe_id}")
def get_recipe(recipe_id: int):
    with closing(get_db()) as conn:
        row = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="unknown recipe")
    return _row_to_recipe(row)


@app.get("/shopping-list")
def shopping_list(ids: str = Query(..., description="Comma-separated recipe ids, e.g. 1,2,3")):
    """Merge the ingredients of the given recipes into one de-duplicated list.

    - Recipes are processed in the order their ids are given; duplicate ids are ignored.
    - Ingredients are de-duplicated case-insensitively, ignoring surrounding whitespace;
      the first-seen spelling (stripped) and first-seen order are kept. Blank ones are dropped.
    - 422 if `ids` is empty or contains anything that isn't a positive integer.
    - 404 listing the unknown ids if any id doesn't exist.
    """
    parts = [p.strip() for p in ids.split(",")]
    if not parts or any(not (p.isascii() and p.isdigit()) for p in parts):
        raise HTTPException(status_code=422, detail="ids must be a comma-separated list of integers")
    recipe_ids = list(dict.fromkeys(int(p) for p in parts))

    with closing(get_db()) as conn:
        placeholders = ",".join("?" * len(recipe_ids))
        rows = conn.execute(
            f"SELECT * FROM recipes WHERE id IN ({placeholders})", recipe_ids
        ).fetchall()
    by_id = {r["id"]: _row_to_recipe(r) for r in rows}
    missing = [rid for rid in recipe_ids if rid not in by_id]
    if missing:
        raise HTTPException(status_code=404, detail={"message": "unknown recipe ids", "ids": missing})

    seen: set[str] = set()
    items: list[str] = []
    for rid in recipe_ids:
        for ingredient in by_id[rid]["ingredients"]:
            name = ingredient.strip()
            key = name.casefold()
            if name and key not in seen:
                seen.add(key)
                items.append(name)
    return {"recipe_ids": recipe_ids, "ingredients": items}
