"""Data Explorer — MCP server for Week 5.

Wraps the open `mledoze/countries` dataset and exposes it to an agent as two MCP tools
over STDIO:

  * search_countries(query, limit)  -> list of {name, capital, region, subregion}
  * get_country_details(name)       -> {name, official_name, cca3, currencies,
                                        languages, borders, flag_url}

Error contract (both tools): the server never raises to the client. Every failure is
returned as a structured {"error": <code>, "message": <human text>} object so the
model can read it and decide what to do next.

Setup:
    pip install -r requirements.txt
Run (STDIO):
    python server.py
"""
from __future__ import annotations

import unicodedata

import httpx
from mcp.server.fastmcp import FastMCP

DATA_URL = "https://raw.githubusercontent.com/mledoze/countries/master/countries.json"
FLAG_URL = "https://raw.githubusercontent.com/mledoze/countries/master/data/{cca3}.svg"

TIMEOUT_SECONDS = 15
MAX_QUERY_LENGTH = 100
MAX_LIMIT = 50

mcp = FastMCP("data-explorer")

_countries: list[dict] | None = None  # in-memory cache of the dataset


class UpstreamError(Exception):
    """Raised when the dataset can't be fetched or parsed. Carries a stable code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _error(code: str, message: str) -> dict:
    return {"error": code, "message": message}


def load_countries() -> list[dict]:
    """Download the dataset once and cache it. Raises UpstreamError on any failure."""
    global _countries
    if _countries is not None:
        return _countries
    try:
        resp = httpx.get(DATA_URL, timeout=TIMEOUT_SECONDS, follow_redirects=True)
        resp.raise_for_status()
        data = resp.json()
    except httpx.TimeoutException:
        raise UpstreamError("upstream_timeout", f"Dataset request timed out after {TIMEOUT_SECONDS}s. Try again.")
    except httpx.HTTPStatusError as exc:
        raise UpstreamError("upstream_http_error", f"Dataset server returned HTTP {exc.response.status_code}.")
    except httpx.HTTPError as exc:
        raise UpstreamError("upstream_unreachable", f"Could not reach the dataset server: {type(exc).__name__}.")
    except ValueError:
        raise UpstreamError("upstream_bad_data", "Dataset response was not valid JSON.")
    if not isinstance(data, list):
        raise UpstreamError("upstream_bad_data", "Dataset response had an unexpected shape.")
    _countries = data  # only cache a good response
    return _countries


def _validate_text(value, field: str) -> tuple[str | None, dict | None]:
    """Return (clean_value, None) or (None, error_dict)."""
    if not isinstance(value, str):
        return None, _error("invalid_input", f"{field} must be a string.")
    clean = value.strip()
    if not clean:
        return None, _error("invalid_input", f"{field} must not be empty.")
    if len(clean) > MAX_QUERY_LENGTH:
        return None, _error("invalid_input", f"{field} must be at most {MAX_QUERY_LENGTH} characters.")
    return clean, None


def _names(c: dict) -> tuple[str, str]:
    name = c.get("name") or {}
    return name.get("common", ""), name.get("official", "")


def _fold(text: str) -> str:
    """Lower-case and strip accents so "Turkiye" matches "Türkiye"."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def _search_keys(c: dict) -> list[str]:
    """Every folded name a user might type: common, official and alternate spellings
    (the dataset lists e.g. "Republic of Turkey" as an alternate for Türkiye)."""
    common, official = _names(c)
    return [_fold(n) for n in (common, official, *(c.get("altSpellings") or [])) if n]


@mcp.tool()
def search_countries(query: str, limit: int = 5) -> list[dict]:
    """Search countries by (partial) name. Returns up to `limit` results (1-50) as
    {name, capital, region, subregion}. An empty list means no country matched."""
    q, err = _validate_text(query, "query")
    if err:
        return [err]
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_LIMIT:
        return [_error("invalid_input", f"limit must be an integer between 1 and {MAX_LIMIT}.")]
    try:
        countries = load_countries()
    except UpstreamError as exc:
        return [_error(exc.code, exc.message)]

    q = _fold(q)
    results = []
    for c in countries:
        if any(q in key for key in _search_keys(c)):
            results.append(
                {
                    "name": _names(c)[0],
                    "capital": (c.get("capital") or [None])[0],
                    "region": c.get("region"),
                    "subregion": c.get("subregion"),
                }
            )
            if len(results) == limit:
                break
    return results


def _find_country(countries: list[dict], name: str) -> tuple[dict | None, list[str]]:
    """Resolve a name to one country.

    1. Exact (accent-insensitive) match on common/official name, an alternate spelling,
       or a cca2/cca3 code wins.
    2. Otherwise, if exactly ONE country partially matches, return it ("turkey" ->
       Türkiye via its alternate spelling "Republic of Turkey").
    3. Otherwise return the partial matches as suggestions (none -> not found).
    """
    key = _fold(name)
    for c in countries:
        codes = {_fold(str(c.get("cca2", ""))), _fold(str(c.get("cca3", "")))}
        if key in _search_keys(c) or key in codes:
            return c, []
    partial = [c for c in countries if any(key in k for k in _search_keys(c))]
    if len(partial) == 1:
        return partial[0], []
    return None, [_names(c)[0] for c in partial]


@mcp.tool()
def get_country_details(name: str) -> dict:
    """Get details for one country by exact common name, official name, or 2/3-letter
    code (e.g. "Germany", "DEU", "de"). Returns currencies, languages, borders
    (neighbour names) and a flag URL. If the name is ambiguous or unknown, returns
    an error with suggestions."""
    clean, err = _validate_text(name, "name")
    if err:
        return err
    try:
        countries = load_countries()
    except UpstreamError as exc:
        return _error(exc.code, exc.message)

    country, suggestions = _find_country(countries, clean)
    if country is None:
        if suggestions:
            out = _error("ambiguous_name", f"No exact match for '{clean}'. Did you mean one of these?")
            out["suggestions"] = suggestions[:10]
            return out
        return _error("not_found", f"No country matches '{clean}'. Try search_countries first.")

    by_code = {c.get("cca3"): _names(c)[0] for c in countries}
    cca3 = country.get("cca3")
    common, official = _names(country)
    return {
        "name": common,
        "official_name": official,
        "cca3": cca3,
        "currencies": [
            {"code": code, "name": info.get("name"), "symbol": info.get("symbol")}
            for code, info in (country.get("currencies") or {}).items()
        ],
        "languages": sorted((country.get("languages") or {}).values()),
        "borders": [
            {"code": b, "name": by_code.get(b, b)} for b in (country.get("borders") or [])
        ],
        "flag_url": FLAG_URL.format(cca3=cca3.lower()) if cca3 else None,
    }


if __name__ == "__main__":
    mcp.run()
