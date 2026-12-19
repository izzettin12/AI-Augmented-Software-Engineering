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
