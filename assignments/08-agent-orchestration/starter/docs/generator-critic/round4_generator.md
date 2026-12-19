# Round 4 — Generator v3 (commit 49edb14), addressing critic round 2
1. Glued numbers: remainder after the quantity must be end/whitespace/letters-only unit; "6-inch tortilla", "350°F oven", "1-2-3 mix", "2% milk", "2x4 board" unchanged; "2 6-inch tortillas" x2 -> "4 6-inch tortillas"; "200g flour" still scales.
2. factor=1 returns every ingredient exactly as stored. Fraction input renders as fraction when the result's denominator is 2/3/4/8: "1/3 cup" x2 -> "2/3 cup", "1/2 tsp" x3 -> "1 1/2 tsp". Replaced the test that locked in 2.25.
3. Range ends get more precision until distinct ("1 1/2-2 cups" x0.01 -> "0.015-0.02 cups"), else unchanged.
4. Scientific notation ("1e3 g") left unchanged, documented, tested.
30 tests pass. Remaining limits: no unit/plural adjustment; "2, beaten" left unchanged.
