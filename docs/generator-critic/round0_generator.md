# Round 0 — Generator v1 (commit c8163c6)
Implemented GET /recipes/{id}/scaled?factor=F: scales a leading integer/decimal quantity
(regex ^\s*(\d+(?:\.\d+)?)(.*)$), formats to <=2 decimals, factor: float = Query(gt=0),
404 via get_recipe, adds "factor" to response. 5 new tests, 18 passed.
Self-reported gaps: fractions ("1/2 cup" -> "0.5/2 cup"), mixed numbers, ranges ("2-3"),
unicode fractions, comma decimals, rounding tiny results to "0", inf/nan factor, no upper
bound on factor, response shape changed by extra "factor" key.
