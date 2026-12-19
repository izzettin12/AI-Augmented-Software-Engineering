# Week 8 — Writeup: Agent Orchestration (Recipe Box)

> ⚠️ **Abed — before submitting:** rewrite section 5 in your own words. Everything else
> describes what actually ran.

**Agents used.** Claude (Anthropic) as the orchestrator, launching separate Claude agent
sessions. Each sub-agent started fresh, saw only the instructions it was given, and was
confined to one git worktree.

## 1. Part I — Concurrent agents

**Tasks** (independent, from `docs/TASKS.md`):
- **Task A, shopping list:** `GET /shopping-list?ids=1,2,3`
- **Task B, tag filter:** `GET /recipes?tag=breakfast`

**Worktree setup:**
```bash
git worktree add ../recipe-task-a -b task-a
git worktree add ../recipe-task-b -b task-b
git worktree list
# /home/claude/work/week8          68f966e [main]
# /home/claude/work/recipe-task-a  68f966e [task-a]
# /home/claude/work/recipe-task-b  68f966e [task-b]
```

I launched both agents **at the same time, in the background**. Each finished on its
own: A in about 29 s and B in about 26 s, with overlapping runtimes.

| Agent | Commit | Result |
|---|---|---|
| A, shopping list | `4229b96` | 8 tests pass. Ingredients are de-duplicated (ignoring case and whitespace, keeping the first spelling); malformed ids give 422; unknown ids give 404 with a list of them |
| B, tag filter | `4d11c1b` | 8 tests pass. Matching ignores case and whitespace; blank tag gives 422; unknown tag gives `[]` |

**How I kept them from colliding:**
1. **Filesystem isolation.** Each agent's prompt set a hard boundary ("only read/write
   inside your worktree; don't push, merge or switch branches"). Each worktree also
   has its own `recipes.db`, because the path is relative to `main.py`, so concurrent
   `pytest` runs never shared a database.
2. **Placement rules to shrink conflicts.** A was told to add its endpoint *at the end*
   of `main.py`. B was told to change only the body of `list_recipes`. Both put tests at
   the end of `test_main.py`.
3. **Tests independent of DB state.** Each test creates its own rows (B uses `uuid`
   tags), so the order the branches merge in can't break them.
4. **Each agent reported its own conflict risk** (both predicted the "both appended at
   the end of the file" conflict).

**What actually collided when I merged:**
```
git merge --no-ff task-a   -> clean
git merge --no-ff task-b   -> CONFLICT (content) in README.md and test_main.py
                              main.py auto-merged
```
Both conflicts were the predicted add/add kind: two new bullet points in the README's
Endpoints list, and two blocks of tests at the end of the file. I resolved them by
keeping both sides and moving B's `import uuid` to the top. `main.py` merged cleanly
because the edits were in different places. **13/13 tests pass after the merge**
(commit `92bcde5`).

**Risks I saw.** Parallel agents don't conflict on logic, only on *shared hotspots*: the
import line, end-of-file appends and the README list. A real semantic risk would be both
agents changing `list_recipes`'s response shape; nothing catches that except a test on
the merged result. So the merged `pytest` run is the real gate, not each branch being
green on its own.

## 2. Part II — Generator–critic loop (task 3: ingredient scaling)

**Setup.** One **generator** agent (kept the same session across rounds, so it
remembered its own code) and one **critic** agent (a separate session that never saw the
generator's reasoning, only the diff). The critic was **not allowed to edit** and had to
*probe with real HTTP requests* and score against a fixed rubric
(`docs/generator-critic/RUBRIC.md`):

> Correctness, tests and clarity are each scored 1–5. ACCEPT only if every score is at
> least 4 and no correctness finding remains.

Full transcripts are in `docs/generator-critic/round0…round5`. Summary:

| Round | Who | Commit | Outcome |
|---|---|---|---|
| 0 | Generator v1 | `c8163c6` | Scales a leading integer or decimal. 18 tests |
| 1 | Critic | — | **REVISE** · C 2 / T 3 / Cl 4 |
| 2 | Generator v2 | `e021af6` | Exact fractions, ranges, factor bounds. 24 tests |
| 3 | Critic | — | **REVISE** · C 3 / T 4 / Cl 4 |
| 4 | Generator v3 | `49edb14` | Glued numbers left alone, factor=1 changes nothing, fractions kept as fractions. 30 tests |
| 5 | Critic | — | **ACCEPT** · C 4 / T 5 / Cl 4 |

That is **two full revision rounds** (v1 → v2 → v3).

**Round 1 critic, key evidence from probes:**
```
"1/2 tsp salt"     x2  -> "2/2 tsp salt"       (should be "1 tsp")
"1 1/2 cups sugar" x2  -> "2 1/2 cups sugar"   (should be 3)
"2-3 eggs"         x2  -> "4-3 eggs"
factor=inf / 1e400     -> HTTP 500
"1 egg"        x0.001  -> "0 egg"
VERDICT: REVISE
```

**Round 3 critic.** All 8 round-1 findings were verified fixed, but the fixes **added
new bugs**:
```
"6-inch tortilla"  x2  -> "12-inch tortilla"   (a size, not a quantity)
"350°F oven"       x2  -> "700°F oven"
"1/3 cup oil"      x1  -> "0.33 cup oil"       (factor 1 should change nothing)
"1 1/2-2 cups"  x0.01  -> "0.02-0.02 cups"     (range collapsed)
VERDICT: REVISE
```

**Round 5 critic.** Everything passed. It also checked that the stricter rule didn't
break normal ingredients (`"2 eggs, beaten"` → `"4 eggs, beaten"`, `"200g flour"` →
`"400g flour"`, `"1 (14 oz) can"` → `"2 (14 oz) can"`). Non-blocking nits it left open:
`"2kg/4lb beef"` only scales the first quantity, and fraction output stops at eighths.
**VERDICT: ACCEPT.**

**What the loop bought.** v1 passed all its own tests and still had 5 correctness bugs.
The second round mattered most: the generator's fixes *created* the "6-inch → 12-inch"
and "1/3 → 0.33" problems, and only an independent reviewer probing real requests caught
them.

## 3. Autonomy levels and supervision

| Agent | Allowed | Not allowed | How I supervised |
|---|---|---|---|
| A, B (parallel) | Edit files in its own worktree, run pytest, commit to its own branch | Touch other worktrees, push, merge, switch branches | Read each report, then **I** merged and ran the full suite on main |
| Generator | Same as above, in `recipe-task-c` | Same | Got only the critic's written findings, never its code |
| Critic | Read files, run pytest and its own probe scripts | **Any edit** | Fixed rubric with an explicit ACCEPT bar; I passed its findings to the generator unchanged |

Merging, resolving conflicts and pushing were reserved for the orchestrator, since those
are the steps that affect shared state.

Final state: `main` = A + B + C, with **30 tests passing**.

## 4. Endpoints added
- `GET /shopping-list?ids=1,2,3`
- `GET /recipes?tag=breakfast`
- `GET /recipes/{id}/scaled?factor=2` (factor 0.01–100)

See `README.md` for the exact behaviour of each.

## 5. What I learned (DRAFT — rewrite in your own words)

Running agents in parallel was easy once each had its own worktree. The hard part moved
to integration: the conflicts were all in shared "hotspot" lines (imports, file endings,
the README list), so I learned to give agents placement rules up front and to treat the
merged test run as the real gate. The generator–critic loop was worth its cost: the first
version passed its own tests but had five real bugs, and the second round showed that
fixes create new bugs, which a reviewer that can only read, not write, caught by probing
actual behaviour. The biggest lever was the critic's rubric. With a vague "review this"
it would either nitpick forever or approve too early; an explicit ACCEPT bar made the
loop end at the right time.
