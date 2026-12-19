# Week 6 — Writeup: AI Code Review & Testing (Habit Tracker)

> ⚠️ **Abed — 10 minutes to finish this one:**
> 1. Go to https://coderabbit.ai → **Sign in with GitHub** → add the repo
>    `izzettin12/AI-Augmented-Software-Engineering`. It must stay public, which it is.
> 2. On PR #1 and PR #2, comment `@coderabbitai review`. `.coderabbit.yaml` on this branch
>    already tells it to review PRs into `week6-*` branches, not only `main`.
> 3. When the reviews appear, copy 2–3 of CodeRabbit's comments per PR into the tables
>    in section 3 and fill in the "AI said" column.
> 4. Read both diffs yourself. The "manual review" below was done by the coding agent
>    acting as reviewer, so add anything **you** notice, then rewrite section 4 in your
>    own words.

**Implementation agent:** Claude (one-shot prompt per task). **AI PR reviewer:**
CodeRabbit.

## 1. The two PRs

| PR | Task | Branch | Commits |
|---|---|---|---|
| [#1](https://github.com/izzettin12/AI-Augmented-Software-Engineering/pull/1) | Validation (task 2) | `week6-validation` → `week6-izzettin12` | `404ab86` one-shot · `5923f9b` review fixes |
| [#2](https://github.com/izzettin12/AI-Augmented-Software-Engineering/pull/2) | Streak (task 1) | `week6-streak` → `week6-izzettin12` | `798f3f4` one-shot · `ccfd7d7` review fixes |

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

## 3. Human review vs AI review

### PR #1 — Validation

The one-shot version passed its own 20 tests and all guardrails. The manual
line-by-line review found these (all fixed in `5923f9b`):

| # | Manual review finding | Evidence | AI said (CodeRabbit) |
|---|---|---|---|
| 1 | `\d` matches Arabic-Indic digits, so the wrong error message was shown | `"٢٠٢٦-٠٩-٢٢"` gave "not a real calendar date" instead of the format error | _TODO_ |
| 2 | Future dates accepted | `"9999-12-31"` gave 200 | _TODO_ |
| 3 | Same day could be checked in twice | the list showed `2026-09-22` twice | _TODO_ |
| 4 | Invisible-only names accepted | `"\u200b"` gave 200 | _TODO_ |
| — | (AI-only findings) | | _TODO_ |

### PR #2 — Streak

| # | Manual review finding | Evidence | AI said (CodeRabbit) |
|---|---|---|---|
| 1 | Uses the server's `date.today()`, so the streak is wrong around midnight for users in other time zones | Istanbul is UTC+3, so the streak is wrong from 00:00 to 03:00 local | _TODO_ |
| 2 | Returns 0 every morning until the user checks in | 30 days then no check-in yet today gave 0 | _TODO_ |
| 3 | Tests locked in that harsh behaviour | `test_compute_streak_zero_without_checkin_today` | _TODO_ |
| — | (AI-only findings) | | _TODO_ |

**Where the AI was better or worse:** _TODO after the reviews. Typical pattern: the AI is
good at local and mechanical issues (naming, missing tests, error handling) and weak at
product and context issues (time zones, what "streak" should mean to a user)._

## 4. What I learned (DRAFT — rewrite in your own words)

Guardrails and LLM review catch different things. black, ruff and pytest are cheap and
deterministic: they stopped the formatting drift, would block SQL f-strings, and made a
failing test fail the build, but both one-shot PRs passed every guardrail and still had
real bugs. Those bugs (time zones, duplicate rows, Unicode digits) only showed up when I
read the diff and asked "what would a real user send?" I'd trust an AI reviewer as a
second pair of eyes that is good at breadth, not as the gate. The guardrails are the
gate, and a human still owns behaviour and product decisions.
