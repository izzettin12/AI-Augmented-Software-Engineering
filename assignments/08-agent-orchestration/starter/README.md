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
  multiplied by `factor` (the stored recipe is not changed). `factor` must be 0.01–100, else 422
  (also for `inf`/`nan`); unknown id → 404. `factor=1` returns every ingredient exactly as stored.
  - Scaled: integers (`200 g flour` → `400 g flour`, `200g` too), decimals (`1.5`), fractions
    (`1/2`), mixed numbers (`1 1/2` → `3`) and ranges (`2-3 eggs` → `4-6 eggs`; `-`/`–`, spaces
    allowed). Only a leading quantity is scaled: `2 6-inch tortillas` → `4 6-inch tortillas`.
  - Output: if the input used fractions and the result has denominator 2, 3, 4 or 8 it stays a
    fraction (`1/3` × 2 → `2/3`, `1/2` × 3 → `1 1/2`); otherwise a decimal with up to 2 places
    (`1.5` × 0.5 → `0.75`, `1/3` × 0.5 → `0.17`). Tiny values keep 2 significant digits so they
    never become `0` (`1/8 tsp` × 0.01 → `0.0012 tsp`); range ends get extra places so they
    never collapse (`1 1/2-2` × 0.01 → `0.015-0.02`).
  - Left unchanged: no leading number (`salt`), number words (`two eggs`), numbers glued to a
    hyphen or symbol (`6-inch`, `350°F`, `2% milk`, `1-2-3`), scientific notation (`1e3 g`),
    Unicode fractions (`½`, `1½`), comma decimals (`1,5 l`), zero denominators. Units and plurals
    aren't adjusted.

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
