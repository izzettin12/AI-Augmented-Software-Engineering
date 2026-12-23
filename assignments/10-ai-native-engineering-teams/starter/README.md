# LLM Gateway & Routing (Week 10)

Two LLM tasks go through one gateway (`call_model`) built on **LiteLLM**:

| Task | Route | Default model | Cost |
|---|---|---|---|
| easy: sentiment | `EASY_MODEL` | `ollama/llama3.2:3b` (local) | $0 to run; estimated at Gemini 2.5 Flash-Lite list price ($0.10 / $0.40 per 1M in/out tokens) |
| hard: bug explanation | `HARD_MODEL` | `ollama/llama3.1:8b` (local) | $0 to run; estimated at Gemini 2.5 Flash list price ($0.30 / $2.50 per 1M) |
| any primary failure | `FALLBACK_MODEL` | `ollama/llama3.2:3b` (local) | as above |

Any LiteLLM model id works. For example, `HARD_MODEL=gemini/gemini-2.5-flash` with `GEMINI_API_KEY` set uses
the hosted model and its real price.

Every model id comes from an env var, so keys are **never** in code.

## Prerequisites
- Python 3.10+
- [Ollama](https://ollama.com), then: `ollama pull llama3.2:3b` and `ollama pull llama3.1:8b`
- Optional: a Gemini API key, only if you point a route at a `gemini/...` model

## Install
```bash
pip install -r requirements.txt
```

## Configure (Windows PowerShell shown; use `export` on mac/Linux)
```powershell
# all optional, these are the defaults:
$env:EASY_MODEL = "ollama/llama3.2:3b"
$env:HARD_MODEL = "ollama/llama3.1:8b"
$env:FALLBACK_MODEL = "ollama/llama3.2:3b"
```

## Run
```bash
python gateway_app.py   # one easy + one hard call
python measure.py       # 10 inputs per task + always-strong baseline -> results.md, results.csv
pytest                  # routing + fallback tests (LiteLLM mocked, no keys needed)
```

### Try the fallback by hand
Point the hard route at a model that will fail, and watch it fall back:
```powershell
$env:HARD_MODEL = "ollama/does-not-exist"; python gateway_app.py
# [gateway] primary failed (...); falling back to ollama/llama3.2:3b
```

## Routing rules
- `route(task)` looks the task up in `ROUTES = {"easy": EASY_MODEL, "hard": HARD_MODEL}`. Unknown tasks raise.
- `call_model()` on any exception (timeout, rate limit, auth error, provider down): **one** hop to `FALLBACK_MODEL`.
  It never falls back from the fallback model itself. If both fail, it raises `AllModelsFailed` with both errors.
- Each call returns the model used, whether it fell back, latency (including any failed attempt) and cost.
