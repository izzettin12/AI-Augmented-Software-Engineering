import uuid

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_create_and_get_recipe():
    r = client.post(
        "/recipes",
        json={"title": "Pancakes", "ingredients": ["flour", "milk"], "tags": ["breakfast"]},
    )
    assert r.status_code == 200
    rid = r.json()["id"]
    r2 = client.get(f"/recipes/{rid}")
    assert r2.status_code == 200
    assert r2.json()["title"] == "Pancakes"
    assert r2.json()["tags"] == ["breakfast"]


def test_list_recipes():
    client.post("/recipes", json={"title": "Toast"})
    r = client.get("/recipes")
    assert r.status_code == 200
    assert any(rec["title"] == "Toast" for rec in r.json())


def test_unknown_recipe_404():
    r = client.get("/recipes/99999")
    assert r.status_code == 404


def _make_recipe(title, ingredients):
    r = client.post("/recipes", json={"title": title, "ingredients": ingredients})
    assert r.status_code == 200
    return r.json()["id"]


def test_shopping_list_merges_ingredients():
    a = _make_recipe("Omelette", ["eggs", "butter"])
    b = _make_recipe("Salad", ["lettuce", "tomato"])
    r = client.get(f"/shopping-list?ids={a},{b}")
    assert r.status_code == 200
    assert r.json()["ingredients"] == ["eggs", "butter", "lettuce", "tomato"]


def test_shopping_list_dedups_case_and_whitespace_keeping_first_spelling():
    a = _make_recipe("Pancakes", ["Flour", "milk", "eggs"])
    b = _make_recipe("Crepes", ["  flour ", "MILK", "sugar", "Eggs"])
    r = client.get(f"/shopping-list?ids={a},{b}")
    assert r.status_code == 200
    assert r.json()["ingredients"] == ["Flour", "milk", "eggs", "sugar"]


def test_shopping_list_follows_order_of_ids_and_ignores_duplicate_ids():
    a = _make_recipe("First", ["apple"])
    b = _make_recipe("Second", ["banana"])
    r = client.get(f"/shopping-list?ids={b}, {a},{b}")
    assert r.status_code == 200
    assert r.json()["ingredients"] == ["banana", "apple"]


def test_shopping_list_malformed_ids_422():
    a = _make_recipe("Toast", ["bread"])
    for bad in [f"{a},abc", "", f"{a},,{a}", "-1", "1.5"]:
        r = client.get("/shopping-list", params={"ids": bad})
        assert r.status_code == 422, bad
    assert client.get("/shopping-list").status_code == 422


def test_shopping_list_unknown_ids_404_lists_them():
    a = _make_recipe("Real", ["salt"])
    missing = [999_999_001, 999_999_002]
    r = client.get(f"/shopping-list?ids={a},{missing[0]},{missing[1]}")
    assert r.status_code == 404
    assert r.json()["detail"]["ids"] == missing

# --- Tag filter: GET /recipes?tag=... ---



def _unique_tag() -> str:
    return f"tag-{uuid.uuid4().hex}"


def test_tag_filter_returns_only_matching_recipes():
    tag = _unique_tag()
    hit = client.post("/recipes", json={"title": "Hit", "tags": [tag, "other"]}).json()["id"]
    client.post("/recipes", json={"title": "Miss", "tags": [_unique_tag()]})
    r = client.get("/recipes", params={"tag": tag})
    assert r.status_code == 200
    assert [rec["id"] for rec in r.json()] == [hit]


def test_tag_filter_is_case_insensitive_and_trims_whitespace():
    tag = _unique_tag()
    rid = client.post("/recipes", json={"title": "Mixed", "tags": [tag.upper()]}).json()["id"]
    r = client.get("/recipes", params={"tag": f"  {tag.lower()}  "})
    assert r.status_code == 200
    assert [rec["id"] for rec in r.json()] == [rid]


def test_tag_filter_no_match_returns_empty_list():
    r = client.get("/recipes", params={"tag": _unique_tag()})
    assert r.status_code == 200
    assert r.json() == []


def test_list_without_tag_still_returns_all():
    a = client.post("/recipes", json={"title": "A", "tags": [_unique_tag()]}).json()["id"]
    b = client.post("/recipes", json={"title": "B"}).json()["id"]
    ids = {rec["id"] for rec in client.get("/recipes").json()}
    assert {a, b} <= ids


def test_blank_tag_returns_422():
    for blank in ["", "   "]:
        r = client.get("/recipes", params={"tag": blank})
        assert r.status_code == 422


# --- Ingredient scaling: GET /recipes/{id}/scaled?factor=... ---


def test_scaled_doubles_leading_quantities():
    rid = _make_recipe("Bread", ["200 g flour", "2 eggs", "salt"])
    r = client.get(f"/recipes/{rid}/scaled", params={"factor": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == rid
    assert body["title"] == "Bread"
    assert body["ingredients"] == ["400 g flour", "4 eggs", "salt"]


def test_scaled_fractional_factor_and_decimal_quantity():
    rid = _make_recipe("Sauce", ["1.5 cups milk", "3 tbsp butter"])
    r = client.get(f"/recipes/{rid}/scaled", params={"factor": 0.5})
    assert r.status_code == 200
    assert r.json()["ingredients"] == ["0.75 cups milk", "1.5 tbsp butter"]


def test_scaled_does_not_modify_stored_recipe():
    rid = _make_recipe("Cake", ["100 g sugar"])
    client.get(f"/recipes/{rid}/scaled", params={"factor": 3})
    assert client.get(f"/recipes/{rid}").json()["ingredients"] == ["100 g sugar"]


def test_scaled_invalid_factor_422():
    rid = _make_recipe("Tea", ["1 bag tea"])
    for bad in ["0", "-2", "abc"]:
        r = client.get(f"/recipes/{rid}/scaled", params={"factor": bad})
        assert r.status_code == 422, bad
    assert client.get(f"/recipes/{rid}/scaled").status_code == 422


def test_scaled_unknown_recipe_404():
    r = client.get("/recipes/999999999/scaled", params={"factor": 2})
    assert r.status_code == 404


# --- Ingredient scaling v2 regressions (critic round 1) ---


def _scaled(ingredients, factor):
    rid = _make_recipe("Scale me", ingredients)
    r = client.get(f"/recipes/{rid}/scaled", params={"factor": factor})
    assert r.status_code == 200, r.text
    return r.json()["ingredients"]


def test_scaled_fractions():
    assert _scaled(["1/2 tsp salt"], 2) == ["1 tsp salt"]
    assert _scaled(["1/2 tsp salt"], 0.5) == ["1/4 tsp salt"]
    assert _scaled(["3/4 cup oil"], 3) == ["2 1/4 cup oil"]


def test_scaled_mixed_numbers():
    assert _scaled(["1 1/2 cups sugar"], 2) == ["3 cups sugar"]
    assert _scaled(["2 1/4 cups flour"], 2) == ["4 1/2 cups flour"]


def test_scaled_ranges():
    assert _scaled(["2-3 eggs"], 2) == ["4-6 eggs"]
    assert _scaled(["2 - 3 eggs"], 2) == ["4 - 6 eggs"]
    assert _scaled(["2–3 eggs"], 0.5) == ["1–1.5 eggs"]
    assert _scaled(["1/2-1 tsp chili"], 2) == ["1-2 tsp chili"]


def test_scaled_tiny_results_never_round_to_zero():
    assert _scaled(["1 cup milk", "1 egg"], 0.01) == ["0.01 cup milk", "0.01 egg"]
    assert _scaled(["1/8 tsp salt"], 0.01) == ["0.0012 tsp salt"]


def test_scaled_unsupported_formats_are_left_unchanged():
    unchanged = ["salt", "two eggs", "½ cup milk", "1½ cups flour", "1 ½ cups flour",
                 "1,5 l water", "1/0 cup nonsense"]
    assert _scaled(unchanged, 2) == unchanged


def test_scaled_factor_bounds_422():
    rid = _make_recipe("Bounds", ["1 cup water"])
    for bad in ["100.01", "1e9", "1e308", "1e400", "inf", "-inf", "nan", "0.009"]:
        r = client.get(f"/recipes/{rid}/scaled", params={"factor": bad})
        assert r.status_code == 422, bad
    for ok, expected in [("100", "100 cup water"), ("0.01", "0.01 cup water")]:
        r = client.get(f"/recipes/{rid}/scaled", params={"factor": ok})
        assert r.status_code == 200, ok
        assert r.json()["ingredients"] == [expected]


# --- Ingredient scaling v3 regressions (critic round 2) ---


def test_scaled_numbers_glued_to_words_or_symbols_are_left_unchanged():
    unchanged = ["6-inch tortilla", "350°F oven", "1-2-3 mix", "2% milk", "2x4 board"]
    assert _scaled(unchanged, 2) == unchanged


def test_scaled_leading_count_before_glued_size_still_scales():
    assert _scaled(["2 6-inch tortillas"], 2) == ["4 6-inch tortillas"]
    assert _scaled(["200g flour", "2tbsp oil"], 2) == ["400g flour", "4tbsp oil"]


def test_scaled_factor_one_is_exact_identity():
    ingredients = ["1/3 cup oil", "007 eggs", "1.50 l water", "2 1/4 cups flour", "2-3 eggs"]
    assert _scaled(ingredients, 1) == ingredients


def test_scaled_common_fractions_stay_fractions():
    assert _scaled(["1/3 cup oil"], 2) == ["2/3 cup oil"]
    assert _scaled(["1/2 tsp salt"], 3) == ["1 1/2 tsp salt"]
    assert _scaled(["1 1/2 cups milk"], 0.5) == ["3/4 cups milk"]
    assert _scaled(["1/4 tsp pepper"], 0.5) == ["1/8 tsp pepper"]
    # Not a common fraction -> decimal; decimal inputs stay decimal.
    assert _scaled(["1/3 cup sugar"], 0.5) == ["0.17 cup sugar"]
    assert _scaled(["1.5 cups milk"], 0.5) == ["0.75 cups milk"]


def test_scaled_range_ends_never_collapse():
    assert _scaled(["1 1/2-2 cups flour"], 0.01) == ["0.015-0.02 cups flour"]
    assert _scaled(["10-11 g yeast"], 0.01) == ["0.1-0.11 g yeast"]


def test_scaled_scientific_notation_left_unchanged():
    assert _scaled(["1e3 g flour", "2E2 ml water"], 2) == ["1e3 g flour", "2E2 ml water"]
