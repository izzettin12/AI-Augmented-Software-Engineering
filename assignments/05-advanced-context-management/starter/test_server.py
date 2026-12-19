"""Tests for the Data Explorer MCP server.

Network failures are simulated with httpx.MockTransport-style patching so the tests
run offline and exercise every error path deterministically.
"""
import httpx
import pytest

import server

FAKE = [
    {
        "name": {"common": "Germany", "official": "Federal Republic of Germany"},
        "cca2": "DE", "cca3": "DEU", "capital": ["Berlin"],
        "region": "Europe", "subregion": "Western Europe",
        "currencies": {"EUR": {"name": "Euro", "symbol": "€"}},
        "languages": {"deu": "German"},
        "borders": ["AUT", "FRA"],
    },
    {
        "name": {"common": "Austria", "official": "Republic of Austria"},
        "cca2": "AT", "cca3": "AUT", "capital": ["Vienna"],
        "region": "Europe", "subregion": "Central Europe",
        "currencies": {"EUR": {"name": "Euro", "symbol": "€"}},
        "languages": {"bar": "Austro-Bavarian German"},
        "borders": ["DEU"],
    },
    {
        "name": {"common": "Guinea", "official": "Republic of Guinea"},
        "cca2": "GN", "cca3": "GIN", "capital": ["Conakry"],
        "region": "Africa", "subregion": "Western Africa",
        "currencies": {}, "languages": {}, "borders": [],
    },
    {
        "name": {"common": "Guinea-Bissau", "official": "Republic of Guinea-Bissau"},
        "cca2": "GW", "cca3": "GNB", "capital": ["Bissau"],
        "region": "Africa", "subregion": "Western Africa",
    },
]


@pytest.fixture(autouse=True)
def reset_cache():
    server._countries = None
    yield
    server._countries = None


@pytest.fixture
def data():
    server._countries = FAKE


def fail_with(monkeypatch, exc):
    def boom(*a, **kw):
        raise exc
    monkeypatch.setattr(server.httpx, "get", boom)


# ---- search_countries ------------------------------------------------------

def test_search_finds_partial_match(data):
    out = server.search_countries("germ")
    assert out == [{"name": "Germany", "capital": "Berlin", "region": "Europe", "subregion": "Western Europe"}]


def test_search_no_results_is_empty_list(data):
    assert server.search_countries("atlantis") == []


def test_search_respects_limit(data):
    assert len(server.search_countries("guinea", limit=1)) == 1


@pytest.mark.parametrize("q", ["", "   ", None, 42, "x" * 101])
def test_search_rejects_bad_query(data, q):
    [err] = server.search_countries(q)
    assert err["error"] == "invalid_input"


@pytest.mark.parametrize("limit", [0, -3, 51, "5", True])
def test_search_rejects_bad_limit(data, limit):
    [err] = server.search_countries("ger", limit=limit)
    assert err["error"] == "invalid_input"


# ---- get_country_details ---------------------------------------------------

def test_details_happy_path(data):
    out = server.get_country_details("Germany")
    assert out["cca3"] == "DEU"
    assert out["currencies"] == [{"code": "EUR", "name": "Euro", "symbol": "€"}]
    assert out["languages"] == ["German"]
    assert out["borders"] == [{"code": "AUT", "name": "Austria"}, {"code": "FRA", "name": "FRA"}]
    assert out["flag_url"].endswith("/data/deu.svg")


@pytest.mark.parametrize("name", ["germany", " Federal Republic of Germany ", "DEU", "de"])
def test_details_accepts_names_and_codes(data, name):
    assert server.get_country_details(name)["name"] == "Germany"


def test_details_missing_fields_are_empty_not_crash(data):
    out = server.get_country_details("Guinea-Bissau")
    assert out["currencies"] == [] and out["languages"] == [] and out["borders"] == []


def test_details_exact_match_wins_over_partial(data):
    assert server.get_country_details("Guinea")["cca3"] == "GIN"


def test_details_ambiguous_returns_suggestions(data):
    out = server.get_country_details("guin")
    assert out["error"] == "ambiguous_name"
    assert set(out["suggestions"]) == {"Guinea", "Guinea-Bissau"}


def test_details_not_found(data):
    assert server.get_country_details("Atlantis")["error"] == "not_found"


@pytest.mark.parametrize("name", ["", "  ", None, ["Germany"]])
def test_details_rejects_bad_input(data, name):
    assert server.get_country_details(name)["error"] == "invalid_input"


# ---- upstream failures (both tools) ----------------------------------------

def _status_error(code):
    req = httpx.Request("GET", server.DATA_URL)
    return httpx.HTTPStatusError("bad", request=req, response=httpx.Response(code, request=req))


@pytest.mark.parametrize(
    "exc, code",
    [
        (httpx.ReadTimeout("slow"), "upstream_timeout"),
        (_status_error(503), "upstream_http_error"),
        (httpx.ConnectError("down"), "upstream_unreachable"),
    ],
)
def test_upstream_errors_are_structured(monkeypatch, exc, code):
    fail_with(monkeypatch, exc)
    assert server.search_countries("ger")[0]["error"] == code
    assert server.get_country_details("Germany")["error"] == code
    assert server._countries is None  # a failure is never cached


def test_bad_json_is_structured(monkeypatch):
    class R:
        def raise_for_status(self): pass
        def json(self): raise ValueError("not json")
    monkeypatch.setattr(server.httpx, "get", lambda *a, **k: R())
    assert server.get_country_details("Germany")["error"] == "upstream_bad_data"


# ---- regression: accented names and alternate spellings (found via MCP client) ----

TURKIYE = {
    "name": {"common": "Türkiye", "official": "Republic of Türkiye"},
    "cca2": "TR", "cca3": "TUR", "altSpellings": ["TR", "Turkiye", "Republic of Turkey"],
    "currencies": {"TRY": {"name": "Turkish lira", "symbol": "₺"}},
    "languages": {"tur": "Turkish"}, "borders": ["DEU"],
}


@pytest.fixture
def data_tr():
    server._countries = FAKE + [TURKIYE]


@pytest.mark.parametrize("name", ["Turkey", "turkiye", "Türkiye", "TUR"])
def test_details_resolves_turkiye_spellings(data_tr, name):
    assert server.get_country_details(name)["cca3"] == "TUR"


def test_search_is_accent_insensitive(data_tr):
    assert [r["name"] for r in server.search_countries("turki")] == ["Türkiye"]
