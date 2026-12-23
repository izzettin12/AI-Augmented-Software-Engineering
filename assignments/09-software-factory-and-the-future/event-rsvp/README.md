# Gatherly — Event RSVP App (Week 9)

A small full-stack event RSVP app, **generated with [bolt.new](https://bolt.new)** and
then reviewed and fixed by hand (see `writeup.md`). Create events, share them, and let
people RSVP yes/no with live capacity tracking.

## Features
- **Events:** create, view, edit and delete (title, description, date/time, location, capacity).
- **RSVPs:** visitors RSVP yes or no with their name and email on the event page.
- **Capacity:** once yes RSVPs reach capacity the event shows **"Event full"** and new
  yes RSVPs are blocked until a spot frees up. You can't edit capacity below the
  current yes count.
- **Live counts:** every event shows yes RSVPs vs. capacity.
- **Validation:** required fields, email format, and friendly error messages on both
  client and server.
- **Privacy and ownership:** the public attendee list shows names only, never emails.
  Whoever creates an RSVP gets a private edit token, stored in their browser, and only
  that browser can change or remove the RSVP.

## Prerequisites
- **Node.js 20+** (includes npm). Check with `node -v`.
- Nothing else: the database is embedded (no Postgres install, no accounts, no keys).

## Install
```bash
npm install
```

## Run (development)
```bash
npm run dev
```
- UI: **http://localhost:5173**
- API: **http://localhost:3001** (the UI proxies `/api` to it)
- Data is stored in `./pgdata`, created automatically on first run. Delete the folder to
  start fresh.

## Run (production build)
```bash
npm run build   # builds the frontend into dist/
npm start       # serves the UI and the API together on http://localhost:3001
```

## Environment
| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `3001` | Port for the API server (and the whole app in production). If you change it in dev, change `server.proxy` in `vite.config.ts` to match |

No `.env` file and no secrets are required.

## Other scripts
- `npm run typecheck`: TypeScript check
- `npm run lint`: ESLint

## Tech
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, lucide-react icons
- **Backend:** Express (Node.js)
- **Database:** [PGlite](https://pglite.dev), real Postgres embedded in Node, stored on disk in `pgdata/`

## API
| Method | Path | Notes |
|---|---|---|
| GET | `/api/events` | All events, each with `yes_count` |
| POST | `/api/events` | Create (`title`, `description`, `startsAt`, `location`, `capacity`) |
| GET / PUT / DELETE | `/api/events/:id` | Read, update or delete one event |
| GET | `/api/events/:id/rsvps` | Public list: `id`, `attendee_name`, `status` only |
| POST | `/api/events/:id/rsvps` | Create an RSVP, or change your own by passing your `editToken`. 409 if full or if the email is someone else's |
| DELETE | `/api/events/:id/rsvps/:rsvpId` | Requires header `X-RSVP-Token: <your edit token>` |
