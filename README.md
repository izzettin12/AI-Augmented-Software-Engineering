# Starter — Recipe Box

A tiny FastAPI + SQLite service with a static frontend. Your playground for concurrent
agents and a generator–critic loop.

## Setup
```bash
pip install -r requirements.txt
pytest                      # 3 tests should pass
uvicorn main:app --reload   # http://localhost:8000  (UI at /, docs at /docs)
```

## Endpoints
- `POST /recipes` `{ "title": ..., "ingredients": [...], "tags": [...] }`
- `GET /recipes`, `GET /recipes/{id}`
- `GET /shopping-list?ids=1,2,3` — merged ingredients of those recipes, de-duplicated case-insensitively (first-seen order/spelling kept); 422 for malformed ids, 404 listing unknown ids
- `GET /recipes?tag=breakfast` — only recipes with that tag (case-insensitive, surrounding
  whitespace ignored); unknown tag → `[]`; blank `tag` → 422
- `GET /recipes/{id}/scaled?factor=2` — the recipe with each ingredient's leading quantity
  multiplied by `factor` (e.g. "200 g flour" → "400 g flour"); ingredients without a leading
  number are unchanged; `factor` must be > 0 (else 422); unknown id → 404

## Parallel work with git worktrees
```bash
git worktree add ../recipe-task-a -b task-a
git worktree add ../recipe-task-b -b task-b
```

## Files
- `main.py` — the app
- `static/index.html` — minimal UI
- `test_main.py` — pytest suite
- `docs/TASKS.md` — independent tasks (safe to run in parallel)
