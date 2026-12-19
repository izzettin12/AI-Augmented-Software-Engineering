# Critic rubric (task 3: ingredient scaling)
Score each 1-5 and give concrete findings with file:line.
1. Correctness — GET /recipes/{id}/scaled?factor=F returns the recipe with quantities scaled.
   Must handle: integers ("200 g flour"), decimals ("1.5 cups milk"), fractions ("1/2 tsp salt"),
   mixed numbers ("1 1/2 cups sugar"), ranges ("2-3 eggs"), ingredients with no quantity ("salt to taste"),
   unknown recipe (404), invalid factor (0, negative, non-numeric, absurdly large) -> 422.
   Output numbers must be human-friendly (no "0.30000000000000004", no "2.0 eggs").
   The stored recipe must NOT be modified.
2. Tests — behavioural, through the public API, success + failure cases, independent of order/DB state.
3. Clarity — readable code, small functions, consistent with existing style, documented behaviour in README.
Verdict: ACCEPT only if every score >= 4 and no correctness finding remains; otherwise REVISE.
Output format: scores, numbered findings, then a final line exactly "VERDICT: ACCEPT" or "VERDICT: REVISE".
