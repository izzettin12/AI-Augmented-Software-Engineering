# Week 6 — Writeup: AI Code Review & Testing (Habit Tracker)

**Implementation agent:** Claude (one-shot prompt per task). **First review pass:** a
line-by-line review of each diff by the coding agent acting as reviewer, probing the
running API. **AI PR reviewer:** CodeRabbit (free OSS plan, "assertive" profile).

## 1. The two PRs

| PR | Task | Branch | Commits |
|---|---|---|---|
| [#1](https://github.com/izzettin12/AI-Augmented-Software-Engineering/pull/1) | Validation (task 2) | `week6-validation` → `week6-izzettin12` | `404ab86` one-shot · `5923f9b` line-by-line review fixes · `f1f622d` CodeRabbit fixes |
| [#2](https://github.com/izzettin12/AI-Augmented-Software-Engineering/pull/2) | Streak (task 1) | `week6-streak` → `week6-izzettin12` | `798f3f4` one-shot · `ccfd7d7` line-by-line review fixes · `4ceadb9` CodeRabbit fixes |

Each PR description covers the problem and approach, the testing done, the tradeoffs,
and what changed after manual review.

## 2. Guardrails (Part I)

| Gate | Command | What it catches |
|---|---|---|
| Format | `black --check .` | Inconsistent formatting. It failed on the starter itself: `main.py` would be reformatted |
| Lint | `ruff check .` (rules E, W, F, I, B, UP, S) | Unused imports (F401), unsorted imports (I001), mutable default arguments (B006), **SQL built from f-strings (S608)**, and Python-version modernizations |
| Tests | `pytest` | Behaviour regressions. A failing test exits non-zero |

Run all three together: `pip install -r requirements-dev.txt && ./check.sh`. CI
(`.github/workflows/week6-ci.yml`) runs the same gates on every push and PR that touches
this assignment, and passes on this branch.

**Proof that a failing test fails the build.** I temporarily added
`assert 1 + 1 == 3`:
```
FAILED test_zz_guardrail_demo.py::test_deliberately_broken - assert (1 + 1) == 3
1 failed, 3 passed
exit code: 1
```

**Proof that ruff catches real problems.** A scratch file produced:
```
F401 `os` imported but unused
B006 Do not use mutable data structures for parameter defaults
S608 Possible SQL injection vector through string-based query construction
```

## 3. Line-by-line review vs. CodeRabbit

**Order of events, stated honestly.** The line-by-line review came first, and its fixes
were pushed (`5923f9b`, `ccfd7d7`) **before** CodeRabbit was connected. So CodeRabbit
reviewed the already-fixed PRs. It could only add findings, not confirm or miss the
earlier ones. The comparison below is about what each pass *found* that the other did
not.

### PR #1 — Validation

| # | Found by | Finding | Evidence (reproduced) | Fixed in |
|---|---|---|---|---|
| 1 | Line-by-line | `\d` in the date regex matches Arabic-Indic digits, giving the wrong error message | `"٢٠٢٦-٠٩-٢٢"` gave "not a real calendar date" | `5923f9b` |
| 2 | Line-by-line | Future dates accepted | `"9999-12-31"` gave 200 | `5923f9b` |
| 3 | Line-by-line | Same day could be checked in twice | list showed `2026-09-22` twice | `5923f9b` (409 check) |
| 4 | Line-by-line | Names made only of invisible characters accepted | `"\u200b"` gave 200 | `5923f9b` (category `Cf`) |
| 5 | **CodeRabbit** | Fix 4 was incomplete: invisible characters **outside** category `Cf` still pass (U+034F COMBINING GRAPHEME JOINER is `Mn`) | `{"name": "\u034f"}` gave **200** | `f1f622d`: default-ignorable code points rejected; visible combining marks (`Café`) still allowed |
| 6 | **CodeRabbit** | Fix 3 was not atomic: two concurrent requests can both pass the `SELECT` before either `INSERT`s | two connections both saw "no row", then both inserted: `['2026-09-22', '2026-09-22']` | `f1f622d`: `UNIQUE INDEX (habit_id, day)` plus `IntegrityError` → 409 |

CodeRabbit's summary: *"no actionable merge-blocking risk"*. Both inline comments were
real, and I reproduced each before fixing it.

### PR #2 — Streak

| # | Found by | Finding | Evidence (reproduced) | Fixed in |
|---|---|---|---|---|
| 1 | Line-by-line | Uses the server's `date.today()`, so the streak is wrong around midnight for users in other time zones | Istanbul is UTC+3, so the streak is wrong from 00:00 to 03:00 local | `ccfd7d7` (`?as_of=`) |
| 2 | Line-by-line | Returns 0 every morning until the user checks in | 30-day run, no check-in yet today, gave 0 | `ccfd7d7` (grace rule + `checked_in_today`) |
| 3 | Line-by-line | Tests locked in that harsh behaviour | `test_compute_streak_zero_without_checkin_today` | `ccfd7d7` |
| 4 | **CodeRabbit** | Date arithmetic overflows at `date.min` | `as_of=0001-01-01` gave **500** (`OverflowError`) | `4ceadb9`: the walk stops at `date.min` |
| 5 | **CodeRabbit** | `as_of: date` lets Pydantic accept non-ISO input | `as_of=0` gave 200 as **1970-01-01**; `2026-09-22T00:00:00` accepted | `4ceadb9`: strict `YYYY-MM-DD` regex + calendar check, 422 otherwise |

### Where each reviewer was better
- **The line-by-line review won on product and context:** time zones, what a "streak"
  should mean to someone who hasn't checked in yet, and tests that encode the wrong
  behaviour. CodeRabbit raised none of these. It reviews code against code, not against
  how a user lives with the feature.
- **CodeRabbit won on edge-of-the-type-system cases:** `date.min` overflow, Pydantic's
  lenient date coercion, Unicode categories beyond `Cf`, and the check-then-insert race.
  All 4 of its findings were real and reproducible, and 2 of them were **gaps in the
  reviewer's own fixes**. A fix is new code and needs its own review.
- **Noise:** zero false positives on these PRs. Each comment came with a concrete input
  that triggers it, which made verification quick.
- **Friction:** the free plan reviews about once an hour, and one review was rate-limited.
  You can't count on it as an instant gate.

Final state: PR #1 has **30 tests**, PR #2 has **23 tests**, and black, ruff and pytest
pass in CI on both.

## 4. What I learned

Guardrails and LLM review catch different things. black, ruff and pytest are cheap and
deterministic: they stopped the formatting drift, would block SQL f-strings, and made a
failing test fail the build, but both one-shot PRs passed every guardrail and still had
real bugs. Those bugs (time zones, duplicate rows, Unicode digits) only showed up when the diff
was read with the question "what would a real user send?" CodeRabbit then found four
more, including two holes in fixes I had just made, which taught me that review has to
cover the fixes too. I'd trust an AI reviewer as a second pair of eyes that is good at
breadth and at strange inputs, not as the gate. The guardrails are the gate, and a
person still owns behaviour and product decisions.
