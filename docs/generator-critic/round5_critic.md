# Round 5 — Critic review of v3
Scores: Correctness 4/5 · Tests 5/5 · Clarity 4/5
All round-2 findings fixed: glued numbers unchanged; factor=1 byte-identical on 34 probes; fractions stay fractions ("1/3" x2 -> "2/3", "1/2" x3 -> "1 1/2"); ranges don't collapse; "1e3 g" unchanged.
No regressions from stricter rule: "2 eggs, beaten" -> "4 eggs, beaten", "200g flour" -> "400g flour", "1 (14 oz) can" -> "2 (14 oz) can", "2-3eggs" -> "4-6eggs".
All rubric edge cases pass; all invalid factors -> 422; 404; stored recipe unchanged.
Non-blocking nits: rare formats ("2, large eggs") left unchanged (safe); "2kg/4lb beef" x2 -> "4kg/4lb beef" (only first quantity scaled); fraction output stops at eighths; range-format loop could be a helper.
VERDICT: ACCEPT
