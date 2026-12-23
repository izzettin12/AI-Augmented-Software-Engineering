# Week 9 — Writeup: The Software Factory (Event RSVP)

## 1. Generation

**Tool:** [bolt.new](https://bolt.new) (Standard agent). Project "Event RSVP Web App",
generated on 23 Dec 2026.

**Prompt.** One prompt: the course's `starter/PROMPT.md`, pasted unchanged:

> Build a small **Event RSVP** web app.
> **Entities** — `Event`: title, description, date/time, location, capacity (integer).
> `RSVP`: attendee name, email, status (`yes` / `no`), linked to an event.
> **Features** — CRUD events; on an event page a visitor can RSVP yes/no with name and
> email; enforce capacity (block new yes RSVPs once full, show "Event full"); live count
> of yes RSVPs vs. capacity; basic validation and friendly errors.
> **Tech** — any modern full-stack default; persistent storage; clean simple UI (event
> list, event detail + RSVP form, create-event form).
> **Deliverable** — a running app with clear instructions to run it locally.

**Iterations: 1 prompt, 0 re-prompts.** Bolt worked autonomously for about 6 minutes (version 1 saved at 15:55)
and reported what it did. It chose React + Vite + Tailwind, an Express API, and PGlite
(embedded Postgres) for storage. It wrote the data layer and UI, then ran its own checks:
"Build and typecheck pass… test the API end-to-end, including the capacity limit… All
capacity logic works… Invalid UUID strings should return a clean 404, not a 500." It
finished with a README. The first version met the whole functional scope, so I put the
effort into evaluation instead of re-prompting, as the scope note suggests.

`git log` in this folder shows the unmodified Bolt export as the first commit and my
fixes as a separate commit, so the diff is exactly "what the human changed".

## 2. Evaluation: what it got right
I ran the API directly and fired 10 concurrent "yes" RSVPs at an event with capacity 2.
Exactly 2 were accepted and 8 got 409 "full". Validation is thorough (lengths, email
format, integer capacity, UUID ids), SQL is parameterized everywhere, deleting an event
cascades to its RSVPs, and capacity can't be edited below the current yes count. The
generated code is honestly better than a quick hand-written first pass would have been.

## 3. Issues found and fixed (all fixed by hand)

### Issue 1 — The README's local-run instructions don't work (bug)
Following Bolt's own README (`npm install && npm run dev`), **every API call failed**:
```
[dev:server] Event RSVP app running at http://localhost:3000
[dev:client] [vite] http proxy error: /api/events
[dev:client] Error: connect ECONNREFUSED 127.0.0.1:3001
GET http://localhost:5173/api/events -> 500
```
The server defaulted to port **3000**, but `vite.config.ts` proxies `/api` to **3001**,
and the README claimed "3001 in dev, 3000 in production". It only worked inside Bolt's
preview environment, which hides the mismatch. That breaks the one deliverable the
prompt was explicit about ("clear instructions to run it locally").

**Fix:** one default port (3001) everywhere, with a comment linking it to the proxy. The
README was rewritten with prerequisites, install, run, environment variables and an API
table. **Verified:** `GET /api/events` through the dev proxy now returns 200, and
creating an event works.

### Issue 2 — Anyone could read every attendee's email, and hijack or delete anyone's RSVP (security / privacy)
Probing the running API:
```
GET  /api/events/:id/rsvps        -> every attendee's email (and the page showed them under "Who's going")
POST /api/events/:id/rsvps  {email: "p0@x.com", name: "Attacker", status: "no"}
                                  -> 201: P0's RSVP silently became "Attacker / no"
DELETE /api/events/:id/rsvps/:id  (no credentials) -> 200: someone else's RSVP deleted
```
The RSVP "upsert by email" treated knowing an email as proof of identity. A malicious
visitor could free up seats by flipping other people to "no", or scrape attendee emails.

**Fix (server + UI):**
- Every RSVP gets a random `edit_token` (uuid, new DB column, added with
  `ADD COLUMN IF NOT EXISTS` so older databases upgrade). The token is returned only to
  the person who created the RSVP, and the UI keeps it in `localStorage`.
- Changing an existing RSVP requires the matching token. Otherwise the request gets
  **409**: "Someone has already RSVP'd with this email…".
- Deleting requires the `X-RSVP-Token` header. Otherwise **403**.
- The public list returns only `id, attendee_name, status, created_at`, and the page no
  longer shows emails.

**Verified:**
```
hijack without token        -> 409
owner changes own RSVP      -> 201 (with token)
anonymous delete            -> 403 "You can only remove your own RSVP."
owner delete with token     -> 200
public list item            -> {"id":…, "attendee_name":"P0", "status":"yes", "created_at":…}
10 concurrent yes, cap 2    -> 2 accepted, 8 × 409, yes_count 2 (capacity still holds)
```

### Issue 3 — Malformed JSON returned a 500 (robustness)
`POST /api/events` with body `{oops` gave **500** "Something went wrong on our end",
which blames the server for a client error and logs a stack trace. **Fix:** the error
handler maps Express's `entity.parse.failed` to **400** "The request body is not valid
JSON."

### Issue 4 — Generated-code hygiene
- **The export shipped the live database:** the downloaded zip contained `pgdata/`,
  including Postgres's `postmaster.pid` lock file. It's gitignored, but anyone unzipping
  the export would start with Bolt's test data and a stale lock. It was removed before
  the first commit.
- **Unused dependency:** `@supabase/supabase-js` was installed but never imported (Bolt
  first planned to use its hosted database, then switched to PGlite). Removed, which
  dropped 13 packages.
- **Lint error:** `npm run lint` failed out of the box (`'useRouter' is defined but never
  used`). Fixed. Lint, typecheck and build are now clean.

### Known limitation (not fixed)
Event times come from an `<input type="datetime-local">` (no time zone) and are parsed
in the **server's** time zone. If the server runs in a different zone from the event
organiser, the stored time shifts. The fix would be to send the browser's UTC offset or
an ISO string with an offset.

## 4. What I learned
Generating was dramatically faster than building by hand: about 6 minutes from one
prompt to a working full-stack app that even tested its own capacity logic. The code
quality was good where the prompt was explicit (validation, capacity, CRUD). It failed
exactly where the prompt was silent or where Bolt's own environment hid the problem: it
never considered *who* is allowed to change an RSVP, and its run instructions only
worked inside Bolt's preview. So the engineer's job shifts from writing code to asking
"what did nobody specify?" and testing outside the generator's comfort zone. If this app
had to **improve itself** with minimal human input, the first thing to break would be
exactly these unstated properties: an agent optimising "users can update their RSVP"
could reopen the hijack hole, because its own tests would pass. The guardrails I'd add
are a fixed security and acceptance test suite the agent can't edit (the probes above,
as tests), a CI check that runs the README's instructions in a clean environment, and
human review required for any change to auth or data-exposure code.
