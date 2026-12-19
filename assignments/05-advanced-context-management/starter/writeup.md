# Week 5 — Writeup: Data Explorer MCP Server

> ⚠️ **Abed — before submitting:** (1) register the server in Claude Desktop (steps in
> README), ask it something like *"What currency does Turkey use and who are its
> neighbours?"*, and paste that chat or a screenshot into section 1b. (2) Rewrite
> section 4 in your own words.

## 1. Transcript of an agent calling both tools

### 1a. MCP client over STDIO (coding agent, scripted session)

The coding agent drove the server through the official `mcp` Python client
(`ClientSession` + `stdio_client`). It launched `python server.py` as a subprocess,
listed the tools, and called each one. Raw output follows. Long border lists are kept
as returned.

**First run (before the bug fix): the problem the client exposed**

```
>>> get_country_details({"name": "Turkey"})
{"error": "not_found", "message": "No country matches 'Turkey'. Try search_countries first."}
```

`search_countries("turk")` returned Turks and Caicos and Turkmenistan, but not Türkiye.
See section 3.

**Final run (after the fix)**

```
TOOLS: ['search_countries', 'get_country_details']

>>> search_countries({"query": "turk"})
{
  "name": "Turks and Caicos Islands",
  "capital": "Cockburn Town",
  "region": "Americas",
  "subregion": "Caribbean"
}
{
  "name": "Turkmenistan",
  "capital": "Ashgabat",
  "region": "Asia",
  "subregion": "Central Asia"
}
{
  "name": "Türkiye",
  "capital": "Ankara",
  "region": "Asia",
  "subregion": "Western Asia"
}

>>> get_country_details({"name": "Turkey"})
{
  "name": "Türkiye",
  "official_name": "Republic of Türkiye",
  "cca3": "TUR",
  "currencies": [
    {
      "code": "TRY",
      "name": "Turkish lira",
      "symbol": "₺"
    }
  ],
  "languages": [
    "Turkish"
  ],
  "borders": [
    {
      "code": "ARM",
      "name": "Armenia"
    },
    {
      "code": "AZE",
      "name": "Azerbaijan"
    },
    {
      "code": "BGR",
      "name": "Bulgaria"
    },
    {
      "code": "GEO",
      "name": "Georgia"
    },
    {
      "code": "GRC",
      "name": "Greece"
    },
    {
      "code": "IRN",
      "name": "Iran"
    },
    {
      "code": "IRQ",
      "name": "Iraq"
    },
    {
      "code": "SYR",
      "name": "Syria"
    }
  ],
  "flag_url": "https://raw.githubusercontent.com/mledoze/countries/master/data/tur.svg"
}

>>> get_country_details({"name": "TUR"})
{
  "name": "Türkiye",
  "official_name": "Republic of Türkiye",
  "cca3": "TUR",
  "currencies": [
    {
      "code": "TRY",
      "name": "Turkish lira",
      "symbol": "₺"
    }
  ],
  "languages": [
    "Turkish"
  ],
  "borders": [
    {
      "code": "ARM",
      "name": "Armenia"
    },
    {
      "code": "AZE",
      "name": "Azerbaijan"
    },
    {
      "code": "BGR",
      "name": "Bulgaria"
    },
    {
      "code": "GEO",
      "name": "Georgia"
    },
    {
      "code": "GRC",
      "name": "Greece"
    },
    {
      "code": "IRN",
      "name": "Iran"
    },
    {
      "code": "IRQ",
      "name": "Iraq"
    },
    {
      "code": "SYR",
      "name": "Syria"
    }
  ],
  "flag_url": "https://raw.githubusercontent.com/mledoze/countries/master/data/tur.svg"
}

>>> get_country_details({"name": "guinea"})
{
  "name": "Guinea",
  "official_name": "Republic of Guinea",
  "cca3": "GIN",
  "currencies": [
    {
      "code": "GNF",
      "name": "Guinean franc",
      "symbol": "Fr"
    }
  ],
  "languages": [
    "French"
  ],
  "borders": [
    {
      "code": "CIV",
      "name": "Ivory Coast"
    },
    {
      "code": "GNB",
      "name": "Guinea-Bissau"
    },
    {
      "code": "LBR",
      "name": "Liberia"
    },
    {
      "code": "MLI",
      "name": "Mali"
    },
    {
      "code": "SEN",
      "name": "Senegal"
    },
    {
      "code": "SLE",
      "name": "Sierra Leone"
    }
  ],
  "flag_url": "https://raw.githubusercontent.com/mledoze/countries/master/data/gin.svg"
}

>>> get_country_details({"name": "united"})
{
  "error": "ambiguous_name",
  "message": "No exact match for 'united'. Did you mean one of these?",
  "suggestions": [
    "United Arab Emirates",
    "United Kingdom",
    "Mexico",
    "Tanzania",
    "United States Minor Outlying Islands",
    "United States",
    "United States Virgin Islands"
  ]
}

>>> get_country_details({"name": "Atlantis"})
{
  "error": "not_found",
  "message": "No country matches 'Atlantis'. Try search_countries first."
}

>>> search_countries({"query": "   "})
{
  "error": "invalid_input",
  "message": "query must not be empty."
}

>>> search_countries({"query": "a", "limit": 500})
{
  "error": "invalid_input",
  "message": "limit must be an integer between 1 and 50."
}
```

### 1b. Claude Desktop

_TODO (Abed): paste the Claude Desktop chat or screenshot here._

## 2. How errors are handled

Both tools follow one contract: **never raise, always return
`{"error": code, "message": text}`**, so the model gets something it can reason about
instead of a dead tool call.

- **Input validation.** Non-strings, blank strings and strings over 100 characters are
  rejected with `invalid_input`. `limit` must be a real integer from 1 to 50. `True` is
  rejected even though Python treats it as `1`.
- **Upstream failures.** `load_countries()` turns every way the fetch can fail into an
  `UpstreamError` with a stable code: `upstream_timeout` (15 s), `upstream_http_error`
  (includes the status), `upstream_unreachable` (DNS/connection), and
  `upstream_bad_data` (bad JSON or the wrong shape). The starter cached whatever came
  back. Now **only a good response is cached**, so one failure doesn't poison the
  session.
- **No results.** For `search_countries`, an empty list is a normal answer, not an error.
  For `get_country_details`, the tool distinguishes `not_found` from `ambiguous_name`,
  and the second one comes with `suggestions` so the agent can ask the user or retry.
- **Missing fields.** Some records lack `currencies`, `languages` or `borders`, so those
  default to empty lists instead of raising `KeyError`.

**Proof from a real outage.** On the first client run, the subprocess started without
the network proxy settings, so it couldn't reach GitHub at all. The server stayed up and
every call returned a clean error:

```
>>> search_countries({"query": "turk"})
{
  "error": "upstream_unreachable",
  "message": "Could not reach the dataset server: ConnectError."
}

>>> get_country_details({"name": "Turkey"})
{
  "error": "upstream_unreachable",
  "message": "Could not reach the dataset server: ConnectError."
}

>>> get_country_details({"name": "TUR"})
{
  "error": "upstream_unreachable",
  "message": "Could not reach the dataset server: ConnectError."
}

>>> get_country_details({"name": "guinea"})
{
  "error": "upstream_unreachable",
  "message": "Could not reach the dataset server: ConnectError."
}

>>> get_country_details({"name": "united"})
{
  "error": "upstream_unreachable",
  "message": "Could not reach the dataset server: ConnectError."
}

>>> get_country_details({"name": "Atlantis"})
{
  "error": "upstream_unreachable",
  "message": "Could not reach the dataset server: ConnectError."
}

>>> search_
...
```

The 35 `pytest` tests cover each error path offline by simulating timeouts, HTTP 503,
connection errors and bad JSON.

## 3. Problems found and fixed

1. **"Turkey" wasn't found.** The dataset's names are "Türkiye" / "Republic of Türkiye",
   so plain substring matching missed both "Turkey" and "turkiye". Fix: match the
   dataset's `altSpellings` (which include "Republic of Turkey") and fold accents
   (NFKD + `casefold`). Regression tests were added.
2. **The flag URL in the starter hint was wrong.** The hint said
   `FLAG_URL.format(cca3=c["cca3"])`, which gives `.../data/TUR.svg`, and that returns
   **404**. The files are lower-case (`tur.svg` returns 200). The tool lower-cases the
   code.
3. **Neighbours came back as raw codes.** `["ARM","AZE",...]` means little to a model, so
   each border is returned as `{code, name}`.

## 4. What I learned (DRAFT — rewrite in your own words)

An MCP server is effectively the agent's field of view: the model can only know what the
tools return, so the return shape decides what it can reason about. Turning every
failure into a structured error code, rather than an exception, let the agent tell "this
country doesn't exist" apart from "the network is down" and react differently. Calling
the tools through a real client caught a bug (the "Turkey" vs "Türkiye" mismatch) that
my unit tests had missed, because the tests used the data I imagined instead of the real
data. Narrow, typed tools with clear limits are also a security boundary: they restrict
exactly what context the agent can pull in.
