"""AI-Native Teams — gateway + routing for Week 10.

Two LLM tasks of different difficulty, both routed through ONE gateway function
(`call_model`) so models can be swapped, logged, priced and failed-over in one place.

Default setup (configurable with env vars, never hardcode keys):
    EASY_MODEL     = ollama/llama3.2:3b         local, $0, fast enough for sentiment
    HARD_MODEL     = gemini/gemini-2.5-flash    hosted, stronger, priced per token
    FALLBACK_MODEL = ollama/llama3.1:8b         local, used if the primary errors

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
HARD_MODEL = os.environ.get("HARD_MODEL", "gemini/gemini-2.5-flash")
FALLBACK_MODEL = os.environ.get("FALLBACK_MODEL", "ollama/llama3.1:8b")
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
    )


def _cost(model: str, resp) -> float:
    """Cost from LiteLLM's provider price map. Local (ollama/*) models cost $0."""
    if model.startswith("ollama/"):
        return 0.0
    try:
        return float(litellm.completion_cost(completion_response=resp) or 0.0)
    except Exception:  # noqa: BLE001  (unknown model in the price map)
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
