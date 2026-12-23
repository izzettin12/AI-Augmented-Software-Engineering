# Week 10 — Writeup: Gateway, Routing & Cost

## 1. Routing and fallback configuration

Every model call goes through one gateway function, `call_model()` in `gateway_app.py`,
built on **LiteLLM**. All models are set through env vars, and **no key is in the
repo**: `.env` is gitignored and `.env.example` holds names only.

| Role | Model (measured run) | Why |
|---|---|---|
| `EASY_MODEL` | `ollama/llama3.2:3b` | Sentiment is a 3-way label, and a small model is enough |
| `HARD_MODEL` | `ollama/llama3.1:8b` | Explaining a bug needs more reasoning |
| `FALLBACK_MODEL` | `ollama/llama3.2:3b` | A different model, so one model or provider failing doesn't take the feature down |

Any LiteLLM model id can be swapped in through env vars without changing code (for
example `HARD_MODEL=gemini/...` with `GEMINI_API_KEY` set). See section 2c for what
happened when I tried that.

**Cost.** Hosted models are priced with `litellm.completion_cost()` on real token usage.
The measured run used local models, which cost $0 to run, so to keep the routing
comparison meaningful each local model's **real token usage is priced at a comparable
hosted tier** (`PRICE_AS` in `gateway_app.py`):
- `llama3.2:3b` is priced as Gemini 2.5 Flash-Lite ($0.10 / $0.40 per 1M input/output
  tokens).
- `llama3.1:8b` is priced as Gemini 2.5 Flash ($0.30 / $2.50 per 1M).

Prices come from LiteLLM's price map, and the costs below are labelled as estimates.

**Rules:**
- `route(task, prompt)` picks the model from `ROUTES = {"easy": EASY_MODEL, "hard": HARD_MODEL}`.
  An unknown task raises `ValueError`, so nothing silently goes to the expensive model.
- **Fallback.** Any exception from the primary (timeout of `LLM_TIMEOUT`, default 60 s;
  rate limit; auth error; model missing; provider down) triggers **one** retry on
  `FALLBACK_MODEL`. The result records `fell_back`, the error, and latency including
  the failed attempt.
- **Loop guard.** It never falls back from the fallback model or from a call that is
  already a fallback. If both fail, it raises `AllModelsFailed` with both errors.
- Output is capped at `LLM_MAX_TOKENS` (300) so one request can't run away on cost.

**Tests** (`pytest`, 11 passing, LiteLLM mocked): routing for each task, unknown task
rejected, fallback on timeout, rate-limit and connection errors, the exact call
sequence `[primary, fallback]` and then stop, no self-retry, reference pricing, and
hosted pricing from the price map.

## 2. Results

Run with `python measure.py` on a Windows laptop (Intel CPU, no GPU), Ollama 0.40,
LiteLLM 1.77.7. Raw data for every call is in `results.csv`.

### 2a. Measured table

| Route | Model | n | p50 latency (s) | mean latency (s) | max (s) | mean cost / req (USD, est.) | total cost (USD, est.) | fallbacks | failures | accuracy |
|---|---|---|---|---|---|---|---|---|---|---|
| easy → EASY_MODEL | `ollama/llama3.2:3b` | 10 | 0.30 | 1.34 | 10.66 | 0.000006 | 0.000059 | 0 | 0 | **10/10** |
| hard → HARD_MODEL | `ollama/llama3.1:8b` | 10 | 41.36 | 39.64 | 41.87 | 0.000705 | 0.007051 | 0 | 0 | n/a |
| baseline: easy → HARD | `ollama/llama3.1:8b` | 10 | 0.57 | 0.61 | 0.86 | 0.000016 | 0.000162 | 0 | 0 | 9/10 |

- Routed policy, 20 requests (10 easy + 10 hard): **$0.007110**
- Always-strong, same 20 requests: **$0.007213**
- Saving across this mix: **1.4%**

(The 10.66 s max on the easy route is the first call loading the model into memory; the
other 9 took 0.27–0.34 s.)

### 2b. What the numbers say
- **For the easy task, routing wins on every axis.** It's **64% cheaper**
  ($0.000059 vs $0.000162), **about 2× faster** (p50 0.30 s vs 0.57 s), and **more
  accurate** (10/10 vs 9/10). The "strong" model answered "Peaceful." to a neutral
  review, which isn't one of the allowed labels. A bigger model isn't automatically
  better at a narrow task.
- **The total saving is only 1.4% because hard requests dominate the bill.** One bug
  explanation (about 250 output tokens at the higher output price) costs about 120×
  more than one routed sentiment label. So in a 50/50 mix, routing the easy half barely moves
  the total. The saving grows with the share of easy traffic: with 90% easy requests,
  the same per-request numbers give about 11%, and the 64% per-request saving on easy
  calls is what you get on the easy half of the traffic.
- **Hard requests are slow on CPU** (about 40 s each), and that cost is time rather than
  dollars. On a laptop, latency is the real constraint, not price.

### 2c. Fallback, seen live (twice)
1. **Hosted model removed.** An earlier run pointed `HARD_MODEL` at
   `gemini/gemini-2.5-flash`. Google answered **404 "This model models/gemini-2.5-flash
   is no longer available to new users"**. The gateway logged it and fell back to the
   local model on every request, and the run completed with no failures:
   ```
   [gateway] primary failed (gemini/gemini-2.5-flash: NotFoundError: ... 404 ...
     "no longer available to new users" ...); falling back to ollama/llama3.1:8b
   hard -> HARD_MODEL   42.86s   '### Bug Explanation  The bug in this code is that it does no...'
   ```
   This is exactly the failure a gateway is for: a provider retires a model, and the
   feature keeps working.
2. **Deliberate failure** (`HARD_MODEL=ollama/does-not-exist`):
   ```
   [gateway] primary failed (ollama/does-not-exist: APIConnectionError: ... model 'does-not-exist' not found);
     falling back to ollama/llama3.2:3b
   [hard] requested=ollama/does-not-exist used=ollama/llama3.2:3b fallback=True latency=16.46s cost=$0.000100
   ```
   It took one hop, a correct answer came back, and there was no loop.

## 3. Recommended routing policy
1. **Closed-form tasks** (classification, extraction, yes/no) go to the small model.
   Here it was cheaper, faster *and* more accurate.
2. **Open-ended reasoning** (explaining or fixing code) goes to the stronger model.
3. **Fallback** goes to a model from a *different* provider than the primary. The
   Gemini 404 showed that a single provider can disappear.
4. **Pin model versions and test them.** Both surprises in this assignment were vendor
   changes: a model retired for new users, and a library version blocked by the OS.
   Treat model ids like dependencies.
5. **Guard quality, not just cost.** Keep the labelled sentiment set as a regression
   check, and only keep the cheap route while its accuracy is at or above the strong
   model's.

**Projected savings.** On this 50/50 mix routing saves 1.4% overall (64% on the easy
half). For a realistic product where most calls are cheap classifications (say 90%
easy), the same measured per-request costs give about 11% overall, and the speed-up
on the easy calls (p50 0.30 s vs 0.57 s) applies to 90% of requests. The bigger lever
for cost is capping or shortening the expensive hard responses, since they are 99% of
the bill.

## 4. What I learned
Treating model calls as infrastructure meant putting them behind one choke point, so
routing, fallback, logging and cost tracking live in one place. That paid off
immediately: when Google retired the model I had configured, nothing broke, because
the fallback handled it. Without the gateway, that change would have broken the
feature. Measuring changed my assumptions. I expected routing to cut cost dramatically,
but in a 50/50 mix the expensive hard requests dominate, so the real win from routing
easy work was speed and accuracy, and the real cost lever was the length of the hard
responses. The fallback loop guard and the env-var model ids were small pieces of code
that mattered most in practice.
