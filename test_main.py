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


# --- Tag filter: GET /recipes?tag=... ---

import uuid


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
