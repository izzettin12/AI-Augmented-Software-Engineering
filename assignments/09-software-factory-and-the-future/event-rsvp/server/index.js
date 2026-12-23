import express from "express";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { initDb } from "./db.js";
import {
  ApiError,
  listEvents,
  getEvent,
  createEvent,
  updateEvent,
  deleteEvent,
  listRsvps,
  upsertRsvp,
  deleteRsvp,
} from "./events.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const app = express();

app.use(express.json());

const api = express.Router();

api.get("/events", async (_req, res, next) => {
  try {
    res.json(await listEvents());
  } catch (err) {
    next(err);
  }
});

api.get("/events/:id", async (req, res, next) => {
  try {
    const event = await getEvent(req.params.id);
    if (!event) throw new ApiError("Event not found.", 404);
    res.json(event);
  } catch (err) {
    next(err);
  }
});

api.post("/events", async (req, res, next) => {
  try {
    res.status(201).json(await createEvent(req.body ?? {}));
  } catch (err) {
    next(err);
  }
});

api.put("/events/:id", async (req, res, next) => {
  try {
    res.json(await updateEvent(req.params.id, req.body ?? {}));
  } catch (err) {
    next(err);
  }
});

api.delete("/events/:id", async (req, res, next) => {
  try {
    res.json(await deleteEvent(req.params.id));
  } catch (err) {
    next(err);
  }
});

api.get("/events/:id/rsvps", async (req, res, next) => {
  try {
    const event = await getEvent(req.params.id);
    if (!event) throw new ApiError("Event not found.", 404);
    res.json(await listRsvps(req.params.id));
  } catch (err) {
    next(err);
  }
});

api.post("/events/:id/rsvps", async (req, res, next) => {
  try {
    res.status(201).json(await upsertRsvp(req.params.id, req.body ?? {}));
  } catch (err) {
    next(err);
  }
});

api.delete("/events/:id/rsvps/:rsvpId", async (req, res, next) => {
  try {
    res.json(await deleteRsvp(req.params.id, req.params.rsvpId, req.get("X-RSVP-Token")));
  } catch (err) {
    next(err);
  }
});

app.use("/api", api);

app.use((err, _req, res, _next) => {
  if (err.type === "entity.parse.failed") {
    return res.status(400).json({ error: "The request body is not valid JSON." });
  }
  if (err instanceof ApiError) {
    return res.status(err.status).json({ error: err.message });
  }
  console.error(err);
  res.status(500).json({ error: "Something went wrong on our end. Please try again." });
});

const dist = path.join(__dirname, "..", "dist");
app.use(express.static(dist));
app.get("*", (_req, res) => {
  res.sendFile(path.join(dist, "index.html"));
});

// Must match the dev proxy target in vite.config.ts (Bolt generated 3000 here and 3001
// there, so `npm run dev` could not reach the API outside Bolt).
const port = process.env.PORT || 3001;

initDb()
  .then(() => {
    app.listen(port, () => {
      console.log(`Event RSVP app running at http://localhost:${port}`);
    });
  })
  .catch((err) => {
    console.error("Failed to initialize database:", err);
    process.exit(1);
  });
