# Round 2 — Generator v2 (commit e021af6), addressing critic round 1
- Fractions/mixed numbers parsed exactly with fractions.Fraction (regex \d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?): "1/2 tsp" x2 -> "1 tsp"; "1 1/2 cups" x2 -> "3 cups".
- Ranges: both ends scaled, separator kept: "2-3 eggs" x2 -> "4-6 eggs".
- factor: Query(ge=0.01, le=100, allow_inf_nan=False): inf/nan/1e9/1e308/1e400 -> 422.
- Tiny results never round to 0: "1 egg" x0.01 -> "0.01 egg".
- Unsupported formats (comma decimals, unicode fractions, 1/0) returned unchanged instead of mangled.
- 6 regression tests; README/docstring list exactly what is supported. 24 passed.
Self-reported limits: output always decimal ("1/3 cup" x1 -> "0.33 cup"); 2 significant digits for tiny values; extra "factor" key in response.
