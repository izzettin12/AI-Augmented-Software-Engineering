# Week 10 — Writeup: Gateway, Routing & Cost

> ⚠️ **Abed — this one needs about 15 minutes on your laptop. Everything is ready:**
> 1. Install Ollama, then `ollama pull llama3.2:3b` and `ollama pull llama3.1:8b`.
> 2. Get a free Gemini API key at https://aistudio.google.com/apikey and set it with
>    `$env:GEMINI_API_KEY="..."` in PowerShell. **Don't put it in any file you commit.**
> 3. `pip install -r requirements.txt`, then `python measure.py`.
> 4. Paste `results.md` into section 2, fill in the two numbers marked `<…>` in section 3,
>    and commit `results.md` and `results.csv` (they contain no keys).
> 5. Rewrite section 4 in your own words.
>
> I couldn't run the live measurement: my sandbox can't reach Ollama or Gemini, and I
> won't make up latency or cost numbers. The code is done and tested (10 tests pass with
> LiteLLM mocked).

## 1. Routing and fallback configuration

All models are set through env vars and **no key is in the repo**. `.env` is gitignored,
and `.env.example` holds names only.

| Role | Model | Why |
|---|---|---|
| `EASY_MODEL` | `ollama/llama3.2:3b` | Sentiment is a 3-way label, and a small local model is enough. Cost $0 |
| `HARD_MODEL` | `gemini/gemini-2.5-flash` | Explaining a bug needs real reasoning. Priced at $0.30 / $2.50 per 1M input/output tokens (LiteLLM price map) |
| `FALLBACK_MODEL` | `ollama/llama3.1:8b` | Local, so it still works when the hosted provider is down or rate-limited |

**Rules (`gateway_app.py`):**
- `route(task, prompt)` picks the model from `ROUTES = {"easy": EASY_MODEL, "hard": HARD_MODEL}`.
  An unknown task raises `ValueError`, so nothing is silently sent to the expensive
  model.
- `call_model(model, prompt)` is the only place a model is called. It returns
  `CallResult(text, model_requested, model_used, fell_back, latency_s, cost_usd, errors)`.
- **Fallback.** Any exception from the primary (timeout of `LLM_TIMEOUT`, default 60 s;
  rate limit; auth error; provider down) triggers **one** retry on `FALLBACK_MODEL`.
- **Loop guard.** It never falls back from the fallback model or from a call that is
  already a fallback. If both fail, it raises `AllModelsFailed` with both error messages.
  Tests check the exact call sequence: `[HARD, FALLBACK]` and then a stop.
- **Cost.** `ollama/*` costs $0; hosted models use `litellm.completion_cost()` on the
  real token usage.

**Tests** (`pytest`, 10 passing): easy goes to the easy model, hard goes to the hard
model, unknown task is rejected, fallback on timeout, rate-limit and connection errors,
no loop when the fallback also fails, no self-retry when the fallback is the primary,
local cost is $0, hosted cost comes from the price map.

## 2. Results (10 inputs per task, 20 routed runs plus a 10-run baseline)

`measure.py` runs:
- 10 sentiment inputs on `EASY_MODEL`, with **known labels**, so accuracy is measured too
- 10 buggy snippets on `HARD_MODEL` (empty-list average, mutable default argument,
  `=+`, SQL injection, and others)
- **Baseline:** the same 10 sentiment inputs on `HARD_MODEL`, meaning "always use the
  strong model"

_TODO (Abed): paste `results.md` here. It has p50, mean and max latency, mean cost per
request, total cost, fallbacks, failures and accuracy for each route._

## 3. Recommended routing policy

**Policy:**
1. Send classification and extraction tasks (short, closed-form output) to the local
   small model.
2. Send open-ended reasoning (explaining or fixing code) to the hosted strong model.
3. Fall back to the local 8B model on any hosted error.
4. Keep this only while easy-task accuracy on the labelled set stays at or above the
   strong model's accuracy minus 1 (out of 10). If it drops below that, move the easy
   route to `gemini-2.5-flash-lite` ($0.10 / $0.40 per 1M tokens) instead of the full
   strong model.

**Projected savings** (fill in from `results.md`): routing costs **$<routed total>** for
the 20 requests, against **$<always-strong total>** for always-strong, a saving of
**<saving>%**.

What to expect: the easy route costs $0, so the saving equals the share of the
always-strong bill that came from sentiment calls. Those are short prompts with one-word
answers, so the saving in dollars per request is small, but it grows with volume. At
1M sentiment calls a month with about 25 input and 2 output tokens each, the
strong-model bill would be about (1M × 25 × $0.30 + 1M × 2 × $2.50) / 1M ≈ **$12.50 a
month**, against **$0**. The trade-off is latency: on a laptop CPU a local 3B model can
be *slower* than a hosted API. Check the p50 numbers. If latency matters more than cost
for a user-facing feature, the honest recommendation is to send that task to
`gemini-2.5-flash-lite` instead.

## 4. What I learned (DRAFT — rewrite in your own words)

Treating model calls as infrastructure meant putting them behind one choke point, so
routing, fallback, logging and cost tracking all live in one place instead of being
scattered across features. The fallback logic was the easiest place to introduce a bug:
without an explicit "one hop only" guard, a fallback that also fails could retry forever,
so I tested the exact sequence of models called. Routing by task difficulty only makes
sense if you also measure quality, which is why the sentiment set has known labels;
cheaper is only better while accuracy holds. Finally, keys and model ids belong in the
environment, so the team can swap providers without a code change and nobody commits a
secret.
