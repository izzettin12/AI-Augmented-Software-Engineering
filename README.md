# Gatherly — Event RSVP App

A small full-stack event RSVP app: create events, share them, and let people RSVP
yes/no with live capacity tracking.

## Features

- **Events** — create, view, edit, and delete events (title, description, date/time, location, capacity).
- **RSVPs** — visitors RSVP yes or no with their name and email on the event page.
  Submitting again with the same email updates the existing response.
- **Capacity enforcement** — once yes-RSVPs reach capacity, the event shows
  "Event full" and new yes RSVPs are blocked (until a spot frees up).
- **Live counts** — every event shows yes RSVPs vs. capacity.
- **Validation** — required fields, email format, and friendly error messages on
  both the client and the server.

## Tech

- **Frontend:** React + TypeScript + Vite + Tailwind CSS
- **Backend:** Express (Node.js)
- **Database:** PGlite — a real Postgres that runs embedded in Node, stored in
  the `pgdata/` folder. Data persists across restarts with no setup needed.

## Run it locally

```bash
npm install
npm run dev
```

- Open **http://localhost:5173** — the app UI.
- The API server starts on **http://localhost:3001** (the UI proxies `/api` to it).
- Data is stored in `./pgdata` (created automatically on first run).

### Production build

```bash
npm run build   # builds the frontend into dist/
npm start       # serves the app + API together on http://localhost:3001
```

Set `PORT` to use a different port (defaults to 3001 in dev, 3000 in production).
