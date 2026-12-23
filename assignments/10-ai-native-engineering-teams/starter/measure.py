"""Measure the routing policy: 10 inputs per task, latency + cost per request.

Runs three things through the gateway:
  1. easy task on its routed model (EASY_MODEL)        - 10 sentiment inputs
  2. hard task on its routed model (HARD_MODEL)        - 10 buggy snippets
  3. BASELINE: easy task on HARD_MODEL ("always use the strong model"), to compute savings

Sentiment inputs have known labels, so quality (accuracy) is measured too, not just cost.

Writes results.csv (every call) and results.md (summary table). Run:
    python measure.py
"""
from __future__ import annotations

import csv
import statistics
import time

import gateway_app as gw

SENTIMENT = [
    ("This product totally changed my morning routine!", "positive"),
    ("Arrived broken and support never answered my emails.", "negative"),
    ("It's a phone case. It holds the phone.", "neutral"),
    ("Best purchase I've made all year, worth every lira.", "positive"),
    ("The battery dies before lunch. Very disappointed.", "negative"),
    ("Delivery took four days, as stated on the website.", "neutral"),
    ("I love how quiet it is, my kids didn't even wake up.", "positive"),
    ("Overpriced and the app keeps crashing.", "negative"),
    ("The box contains the device, a cable and a manual.", "neutral"),
    ("Not bad, not great. It does what it says.", "neutral"),
]

BUGS = [
    "def avg(xs): return sum(xs) / len(xs)",
    "def last(xs): return xs[len(xs)]",
    "def add_item(item, bucket=[]):\n    bucket.append(item)\n    return bucket",
    "for i in range(len(items)):\n    if items[i] == target:\n        items.remove(items[i])",
    "def is_even(n): return n % 2 == 1",
    "total = 0\nfor price in prices:\n    total =+ price",
    "def read(path):\n    f = open(path)\n    return f.read()",
    "if user.role == 'admin' or 'owner':\n    grant_access()",
    "def factorial(n):\n    return n * factorial(n - 1)",
    "query = f\"SELECT * FROM users WHERE name = '{name}'\"\ncursor.execute(query)",
]


def normalize_label(text: str) -> str:
    t = text.strip().lower()
    for label in ("positive", "negative", "neutral"):
        if label in t:
            return label
    return t[:20]


def run_one(route_name: str, task: str, model: str, prompt: str, expected: str | None):
    started = time.perf_counter()
    try:
        r = gw.call_model(model, prompt)
        row = {
            "route": route_name, "task": task, "model_requested": model,
            "model_used": r.model_used, "fell_back": r.fell_back,
            "latency_s": round(r.latency_s, 3), "cost_usd": r.cost_usd,
            "output": r.text.replace("\n", " ")[:200], "error": "; ".join(r.errors),
        }
    except gw.AllModelsFailed as exc:
        row = {
            "route": route_name, "task": task, "model_requested": model, "model_used": "",
            "fell_back": True, "latency_s": round(time.perf_counter() - started, 3),
            "cost_usd": 0.0, "output": "", "error": str(exc),
        }
    if expected is not None:
        row["correct"] = normalize_label(row["output"]) == expected
    print(f"{route_name:<24} {row['latency_s']:>7.2f}s  ${row['cost_usd']:.6f}  {row['output'][:60]!r}")
    return row


def summarize(rows, route_name):
    rs = [r for r in rows if r["route"] == route_name]
    lat = [r["latency_s"] for r in rs]
    cost = [r["cost_usd"] for r in rs]
    acc = [r["correct"] for r in rs if "correct" in r]
    return {
        "route": route_name,
        "model": rs[0]["model_requested"],
        "n": len(rs),
        "p50_latency_s": round(statistics.median(lat), 2),
        "mean_latency_s": round(statistics.mean(lat), 2),
        "max_latency_s": round(max(lat), 2),
        "mean_cost_usd": statistics.mean(cost),
        "total_cost_usd": sum(cost),
        "fallbacks": sum(1 for r in rs if r["fell_back"]),
        "failures": sum(1 for r in rs if not r["model_used"]),
        "accuracy": f"{sum(acc)}/{len(acc)}" if acc else "n/a",
    }


def main() -> None:
    rows = []
    for text, label in SENTIMENT:
        prompt = f"Reply with one word (positive/negative/neutral): {text}"
        rows.append(run_one("easy -> EASY_MODEL", "sentiment", gw.EASY_MODEL, prompt, label))
    for code in BUGS:
        prompt = f"Explain the bug in this code and suggest a fix:\n{code}"
        rows.append(run_one("hard -> HARD_MODEL", "bug", gw.HARD_MODEL, prompt, None))
    for text, label in SENTIMENT:
        prompt = f"Reply with one word (positive/negative/neutral): {text}"
        rows.append(run_one("baseline easy -> HARD", "sentiment", gw.HARD_MODEL, prompt, label))

    fields = ["route", "task", "model_requested", "model_used", "fell_back",
              "latency_s", "cost_usd", "correct", "output", "error"]
    with open("results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})

    summaries = [summarize(rows, n) for n in
                 ("easy -> EASY_MODEL", "hard -> HARD_MODEL", "baseline easy -> HARD")]
    routed = summaries[0]["total_cost_usd"] + summaries[1]["total_cost_usd"]
    always_strong = summaries[2]["total_cost_usd"] + summaries[1]["total_cost_usd"]
    saving = (1 - routed / always_strong) * 100 if always_strong else 0.0

    lines = [
        "| Route | Model | n | p50 latency (s) | mean latency (s) | max (s) | mean cost / req (USD) | total cost (USD) | fallbacks | failures | accuracy |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        lines.append(
            f"| {s['route']} | `{s['model']}` | {s['n']} | {s['p50_latency_s']} | {s['mean_latency_s']} | "
            f"{s['max_latency_s']} | {s['mean_cost_usd']:.6f} | {s['total_cost_usd']:.6f} | "
            f"{s['fallbacks']} | {s['failures']} | {s['accuracy']} |"
        )
    lines += [
        "",
        "Latency and token counts are measured. Local (ollama/*) costs are ESTIMATES: real",
        "token usage priced at the hosted tier in gateway_app.PRICE_AS.",
        "",
        f"- Routed policy, 20 requests (10 easy + 10 hard): **${routed:.6f}**",
        f"- Always-strong, same 20 requests: **${always_strong:.6f}**",
        f"- Saving from routing: **{saving:.1f}%**",
    ]
    with open("results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n" + "\n".join(lines))


if __name__ == "__main__":
    main()
