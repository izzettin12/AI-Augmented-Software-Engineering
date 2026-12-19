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
