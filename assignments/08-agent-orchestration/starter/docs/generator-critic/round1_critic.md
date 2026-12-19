# Round 1 — Critic review of v1
Scores: Correctness 2/5 · Tests 3/5 · Clarity 4/5
1. Fractions broken (main.py:142): "1/2 tsp salt" x2 -> "2/2 tsp salt"; x0.5 -> "0.5/2 tsp salt".
2. Mixed numbers broken: "1 1/2 cups sugar" x2 -> "2 1/2 cups sugar" (expected 3).
3. Ranges broken: "2-3 eggs" x2 -> "4-3 eggs".
4. Huge/infinite factor: factor=inf -> 500; 1e400 -> 500; 1e308 -> "inf g flour"; 1e9 accepted. Need an upper bound.
5. Tiny results round to zero: factor=0.001 -> "0 cups milk", "0 egg".
6. Passing: integers, decimals (no float artefacts), "3.0" -> "3", "salt to taste" unchanged, 0/-1/abc -> 422, 404, stored recipe unchanged, 18 tests pass.
7. Tests miss fractions, mixed numbers, ranges, huge factor, tiny rounding.
8. README/docstring understate limits: unsupported formats come out WRONG, not unchanged.
VERDICT: REVISE
