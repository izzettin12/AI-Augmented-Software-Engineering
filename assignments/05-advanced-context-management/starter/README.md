# Data Explorer — MCP Server (Week 5)

An MCP server over STDIO that lets an agent look up countries from the open
[mledoze/countries](https://github.com/mledoze/countries) dataset (no API key). The
dataset is fetched over HTTPS on the first call and cached in memory.

## Install

Python 3.10+.

```bash
pip install -r requirements.txt
```

## Run

```bash
python server.py
```

The server speaks MCP over STDIO, so it prints nothing and waits for a client. That is
normal.

## Register in Claude Desktop

Open Claude Desktop → Settings → Developer → Edit Config, and add the server to
`claude_desktop_config.json` (use your own absolute paths):

```json
{
  "mcpServers": {
    "data-explorer": {
      "command": "C:\\path\\to\\python.exe",
      "args": ["C:\\path\\to\\week5\\server.py"]
    }
  }
}
```

Restart Claude Desktop. The tools appear under the tools (hammer) icon. Any MCP-aware IDE
takes the same `command` + `args` pair.

## Test

```bash
pip install pytest
pytest            # 35 tests, all offline (network failures are simulated)
```

## Tool reference

Every error comes back as an object, never as a crash:
`{"error": "<code>", "message": "<human-readable text>"}`.

| Error code | When |
|---|---|
| `invalid_input` | empty/blank/non-string/too-long text, or `limit` outside 1–50 |
| `not_found` | nothing matches the name |
| `ambiguous_name` | several countries partially match (comes with `suggestions`) |
| `upstream_timeout` | the dataset request took longer than 15 s |
| `upstream_http_error` | the dataset server returned an HTTP error status |
| `upstream_unreachable` | DNS/connection failure |
| `upstream_bad_data` | the response wasn't the expected JSON list |

A failed fetch is never cached, so the next call retries.

### `search_countries(query: str, limit: int = 5) -> list`

Finds countries whose name (common, official or alternate spelling) contains `query`.
Matching ignores case and accents. An empty list means nothing matched; that isn't an
error.

| Param | Type | Rules |
|---|---|---|
| `query` | string | 1–100 chars after trimming |
| `limit` | int | 1–50, default 5 |

Example: `search_countries("turk")` returns

```json
[
  {"name": "Turks and Caicos Islands", "capital": "Cockburn Town", "region": "Americas", "subregion": "Caribbean"},
  {"name": "Turkmenistan", "capital": "Ashgabat", "region": "Asia", "subregion": "Central Asia"},
  {"name": "Türkiye", "capital": "Ankara", "region": "Asia", "subregion": "Western Asia"}
]
```

### `get_country_details(name: str) -> dict`

Returns one country's currencies, languages, neighbours and flag. `name` can be the
common name, official name, an alternate spelling, or a 2- or 3-letter code (`"Turkey"`,
`"Türkiye"`, `"TUR"`, `"tr"`). It resolves in this order:

1. an exact match (ignoring case and accents)
2. the single partial match, if there's exactly one
3. otherwise `ambiguous_name` with suggestions, or `not_found`

Example: `get_country_details("Turkey")` returns (borders shortened)

```json
{
  "name": "Türkiye",
  "official_name": "Republic of Türkiye",
  "cca3": "TUR",
  "currencies": [{"code": "TRY", "name": "Turkish lira", "symbol": "₺"}],
  "languages": ["Turkish"],
  "borders": [{"code": "ARM", "name": "Armenia"}, {"code": "BGR", "name": "Bulgaria"}, "..."],
  "flag_url": "https://raw.githubusercontent.com/mledoze/countries/master/data/tur.svg"
}
```

Example error: `get_country_details("united")` returns

```json
{"error": "ambiguous_name", "message": "No exact match for 'united'. Did you mean one of these?",
 "suggestions": ["United Arab Emirates", "United Kingdom", "Mexico", "Tanzania", "United States", "..."]}
```
