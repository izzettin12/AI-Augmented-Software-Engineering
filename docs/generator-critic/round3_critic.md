# Round 3 — Critic review of v2
Scores: Correctness 3/5 · Tests 4/5 · Clarity 4/5
All 8 round-1 findings verified fixed by real probes (fractions, mixed, ranges, bounds incl. inf/nan/1e400 -> 422, tiny values, no 500s).
New/remaining:
1. Numbers inside words get scaled: "6-inch tortilla" x2 -> "12-inch tortilla"; "350°F oven" x2 -> "700°F oven"; "1-2-3 x" -> "2-4-3 x".
2. factor=1 is not a no-op and fractions become lossy decimals: "1/3 cup oil" x1 -> "0.33"; "007 eggs" -> "7 eggs". Test at test_main.py:179 locks this in. Fix: identity at factor 1, render common fractions (1/2, 1/3, 1/4, 1/8 ...) as fractions.
3. Range collapse: "1 1/2-2 cups" x0.01 -> "0.02-0.02 cups".
4. Minor: "1e3 g" x2 -> "2e3 g", undocumented.
VERDICT: REVISE
