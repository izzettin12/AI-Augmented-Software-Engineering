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
import re
import sqlite3
import unicodedata
from contextlib import closing
from fractions import Fraction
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


MIN_FACTOR = 0.01
MAX_FACTOR = 100

# One quantity: a mixed number ("1 1/2"), a fraction ("1/2"), or an integer/decimal ("2", "1.5").
_QTY = r"\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?"
# A leading quantity, optionally a range ("2-3", "2 - 3", "2–3"), then the rest of the text.
_LEADING_QUANTITY = re.compile(
    rf"^(?P<lead>\s*)(?P<low>{_QTY})(?:(?P<sep>\s*[-–]\s*)(?P<high>{_QTY}))?(?P<rest>.*)$",
    re.DOTALL,
)


def _parse_quantity(text: str) -> Fraction | None:
    """Parse "2", "1.5", "1/2" or "1 1/2" exactly; None for a zero denominator."""
    parts = text.split()
    total = Fraction(0)
    for part in parts:
        if "/" in part:
            num, den = part.split("/")
            if int(den) == 0:
                return None
            total += Fraction(int(num), int(den))
        else:
            total += Fraction(part)
    return total


def _format_quantity(value: Fraction) -> str:
    """Render a scaled quantity as a plain decimal.

    Whole numbers have no decimals ("400"); otherwise up to 2 decimals ("0.75"). Values that
    would round to 0 at 2 decimals keep 2 significant digits instead ("0.005"), so a
    non-zero quantity never turns into "0".
    """
    if value.denominator == 1:
        return str(value.numerator)
    places = 2
    while round(value, places) == 0:
        places += 1
    if places > 2:
        places += 1  # two significant digits
    return f"{float(round(value, places)):.{places}f}".rstrip("0").rstrip(".")


def _looks_unsupported(rest: str) -> bool:
    """True if the text after the parsed number means we'd misread the quantity.

    E.g. "1,5 l" (comma decimal), "1½ cups" / "1 ½ cups" (Unicode fraction), "1/0 cup".
    """
    if rest[:1].isdigit() or rest[:1] in "/.,":
        return True
    first = rest.lstrip()[:1]
    return bool(first) and not first.isascii() and unicodedata.numeric(first, None) is not None


def _scale_ingredient(ingredient: str, factor: Fraction) -> str:
    """Scale the leading quantity (or range) of an ingredient string.

    "200 g flour" x2 -> "400 g flour"; "1/2 tsp salt" x2 -> "1 tsp salt";
    "1 1/2 cups sugar" x2 -> "3 cups sugar"; "2-3 eggs" x2 -> "4-6 eggs".
    Ingredients without a leading quantity in a supported format are returned unchanged.
    """
    match = _LEADING_QUANTITY.match(ingredient)
    if match is None or _looks_unsupported(match["rest"]):
        return ingredient
    low = _parse_quantity(match["low"])
    high = _parse_quantity(match["high"]) if match["high"] else None
    if low is None or (match["high"] and high is None):
        return ingredient
    scaled = match["lead"] + _format_quantity(low * factor)
    if high is not None:
        scaled += match["sep"] + _format_quantity(high * factor)
    return scaled + match["rest"]


@app.get("/recipes/{recipe_id}/scaled")
def scaled_recipe(
    recipe_id: int,
    factor: float = Query(..., ge=MIN_FACTOR, le=MAX_FACTOR, allow_inf_nan=False),
):
    """Return the recipe with each ingredient's leading quantity multiplied by `factor`.

    - `factor` must be a number from 0.01 to 100 (422 otherwise, including inf/nan); 404 for
      an unknown recipe. The stored recipe is not changed.
    - Supported leading quantities: integers ("2"), decimals ("1.5"), fractions ("1/2"),
      mixed numbers ("1 1/2") and ranges of those ("2-3", "2 - 3", "2–3").
    - Results are written as decimals ("1/2" x3 -> "1.5"), up to 2 places; tiny values keep
      2 significant digits so they never become "0".
    - Anything else is returned unchanged: no leading number ("salt", "a pinch of salt"),
      number words ("two eggs"), Unicode fractions ("½ cup", "1½ cups"), comma decimals
      ("1,5 l") and zero denominators ("1/0 cup"). Units and plurals are not adjusted.
    """
    recipe = get_recipe(recipe_id)
    exact = Fraction(str(factor))
    recipe["ingredients"] = [_scale_ingredient(i, exact) for i in recipe["ingredients"]]
    recipe["factor"] = factor
    return recipe
