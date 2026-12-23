"""AI-Native Teams — gateway + routing for Week 10.

Two LLM tasks of different difficulty, both routed through ONE gateway function
(`call_model`) so models can be swapped, logged, priced and failed-over in one place.

Default setup (configurable with env vars, never hardcode keys):
    EASY_MODEL     = ollama/llama3.2:3b    small local model, fast enough for sentiment
    HARD_MODEL     = ollama/llama3.1:8b    bigger local model for reasoning
    FALLBACK_MODEL = ollama/llama3.2:3b    used if the primary errors

Any LiteLLM model id works, e.g. HARD_MODEL=gemini/gemini-2.5-flash with GEMINI_API_KEY set.

Cost: hosted models are priced from their real token usage with LiteLLM's price map.
Local models cost $0 to run, so each local model is also given an ESTIMATED cost: its
real token usage priced at a comparable hosted tier (PRICE_AS below). This answers
"what would this traffic cost if served by a provider?" and keeps the routing
comparison meaningful.

Setup:
    pip install -r requirements.txt
    ollama pull llama3.2:3b && ollama pull llama3.1:8b
    set GEMINI_API_KEY=...   (Windows)   /   export GEMINI_API_KEY=...   (mac/Linux)
Run:
    python gateway_app.py          # two demo calls
    python measure.py              # 10 inputs per task -> results.md / results.csv
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

import litellm

EASY_MODEL = os.environ.get("EASY_MODEL", "ollama/llama3.2:3b")
HARD_MODEL = os.environ.get("HARD_MODEL", "ollama/llama3.1:8b")
FALLBACK_MODEL = os.environ.get("FALLBACK_MODEL", "ollama/llama3.2:3b")
MAX_TOKENS = int(os.environ.get("LLM_MAX_TOKENS", "300"))

# Local model -> hosted model whose list price is used to estimate its cost.
PRICE_AS = {
    "ollama/llama3.2:3b": "gemini/gemini-2.5-flash-lite",  # small/cheap tier
    "ollama/llama3.1:8b": "gemini/gemini-2.5-flash",  # stronger tier
}
TIMEOUT_SECONDS = float(os.environ.get("LLM_TIMEOUT", "60"))

# Routing table: task name -> primary model. One place to change policy.
ROUTES = {"easy": EASY_MODEL, "hard": HARD_MODEL}


@dataclass
class CallResult:
    text: str
    model_requested: str
    model_used: str
    fell_back: bool
    latency_s: float
    cost_usd: float
    errors: list[str] = field(default_factory=list)


class AllModelsFailed(RuntimeError):
    pass


def _completion(model: str, prompt: str):
    return litellm.completion(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        timeout=TIMEOUT_SECONDS,
        temperature=0,
        max_tokens=MAX_TOKENS,
    )


def _cost(model: str, resp) -> float:
    """USD cost of one response. Hosted: LiteLLM price map on real usage. Local
    (ollama/*): real usage priced at its PRICE_AS hosted tier (an estimate; $0 if the
    local model has no PRICE_AS entry)."""
    try:
        if model.startswith("ollama/"):
            ref = PRICE_AS.get(model)
            if ref is None:
                return 0.0
            usage = resp["usage"]
            prompt_cost, completion_cost = litellm.cost_per_token(
                model=ref,
                prompt_tokens=usage["prompt_tokens"],
                completion_tokens=usage["completion_tokens"],
            )
            return float(prompt_cost + completion_cost)
        return float(litellm.completion_cost(completion_response=resp) or 0.0)
    except Exception:  # noqa: BLE001  (unknown model in the price map, missing usage)
        return 0.0


def call_model(model: str, prompt: str, *, _is_fallback: bool = False) -> CallResult:
    """Single choke point for all model calls: call, price, and fall back on failure.

    Loop guard: at most ONE fallback hop, and never "fall back" to the same model that
    just failed. If the fallback also fails, raise AllModelsFailed with both errors.
    """
    started = time.perf_counter()
    try:
        resp = _completion(model, prompt)
        text = resp["choices"][0]["message"]["content"].strip()
        return CallResult(
            text=text, model_requested=model, model_used=model, fell_back=False,
            latency_s=time.perf_counter() - started, cost_usd=_cost(model, resp),
        )
    except Exception as exc:  # noqa: BLE001  (timeouts, rate limits, auth, provider down)
        error = f"{model}: {type(exc).__name__}: {exc}"[:300]
        if _is_fallback or model == FALLBACK_MODEL:
            raise AllModelsFailed(error) from exc
        print(f"[gateway] primary failed ({error}); falling back to {FALLBACK_MODEL}")
        try:
            result = call_model(FALLBACK_MODEL, prompt, _is_fallback=True)
        except AllModelsFailed as exc2:
            raise AllModelsFailed(f"{error} | fallback {exc2}") from exc2
        result.model_requested = model
        result.fell_back = True
        result.errors.insert(0, error)
        result.latency_s = time.perf_counter() - started  # include the failed attempt
        return result


def route(task: str, prompt: str) -> CallResult:
    """Task-aware routing: easy work goes to the cheap model, hard work to the strong one."""
    if task not in ROUTES:
        raise ValueError(f"unknown task {task!r}; expected one of {sorted(ROUTES)}")
    result = call_model(ROUTES[task], prompt)
    print(
        f"[{task}] requested={result.model_requested} used={result.model_used} "
        f"fallback={result.fell_back} latency={result.latency_s:.2f}s cost=${result.cost_usd:.6f}"
    )
    return result


# --- The two tasks -----------------------------------------------------------------
def classify_sentiment(review: str) -> CallResult:  # EASY
    return route("easy", f"Reply with one word (positive/negative/neutral): {review}")


def explain_bug(code: str) -> CallResult:  # HARD
    return route("hard", f"Explain the bug in this code and suggest a fix:\n{code}")


if __name__ == "__main__":
    print(classify_sentiment("This product totally changed my morning routine!").text)
    print(explain_bug("def avg(xs): return sum(xs) / len(xs)  # crashes on []").text)
