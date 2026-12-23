import { db } from "./db.js";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function assertUuid(id, label = "Event") {
  if (!UUID_RE.test(id)) throw new ApiError(`${label} not found.`, 404);
}

export class ApiError extends Error {
  constructor(message, status = 400) {
    super(message);
    this.status = status;
  }
}

export async function listEvents() {
  return db.query(`
    SELECT e.*,
           COUNT(r.id) FILTER (WHERE r.status = 'yes') AS yes_count
    FROM events e
    LEFT JOIN rsvps r ON r.event_id = e.id
    GROUP BY e.id
    ORDER BY e.starts_at ASC
  `).then(r => r.rows);
}

export async function getEvent(id) {
  if (!UUID_RE.test(id)) return null;
  const res = await db.query(
    `SELECT e.*,
            COUNT(r.id) FILTER (WHERE r.status = 'yes') AS yes_count
     FROM events e
     LEFT JOIN rsvps r ON r.event_id = e.id
     WHERE e.id = $1
     GROUP BY e.id`,
    [id]
  );
  return res.rows[0] || null;
}

// Public list: names and statuses only. Emails and edit tokens are private to the
// person who RSVP'd and are never returned here.
export async function listRsvps(eventId) {
  const res = await db.query(
    `SELECT id, attendee_name, status, created_at
     FROM rsvps WHERE event_id = $1 ORDER BY created_at ASC`,
    [eventId]
  );
  return res.rows;
}

function validateEventInput(body, { partial = false } = {}) {
  const out = {};
  const errors = [];

  const fields = ["title", "description", "startsAt", "location", "capacity"];
  for (const f of fields) {
    if (partial && !(f in body)) continue;
    if (!(f in body)) {
      errors.push(`${f} is required.`);
    }
  }
  if (errors.length) throw new ApiError(errors.join(" "));

  if ("title" in body) {
    const t = String(body.title).trim();
    if (!t) errors.push("Title is required.");
    else if (t.length > 200) errors.push("Title must be 200 characters or fewer.");
    else out.title = t;
  }
  if ("description" in body) {
    const d = body.description == null ? "" : String(body.description).trim();
    if (d.length > 2000) errors.push("Description must be 2000 characters or fewer.");
    else out.description = d;
  }
  if ("startsAt" in body) {
    const d = new Date(body.startsAt);
    if (!body.startsAt || Number.isNaN(d.getTime())) {
      errors.push("Please provide a valid date and time.");
    } else {
      out.starts_at = d.toISOString();
    }
  }
  if ("location" in body) {
    const l = String(body.location).trim();
    if (!l) errors.push("Location is required.");
    else if (l.length > 300) errors.push("Location must be 300 characters or fewer.");
    else out.location = l;
  }
  if ("capacity" in body) {
    const c = Number(body.capacity);
    if (!Number.isInteger(c) || c < 1) {
      errors.push("Capacity must be a whole number of at least 1.");
    } else if (c > 100000) {
      errors.push("Capacity must be 100000 or fewer.");
    } else {
      out.capacity = c;
    }
  }

  if (errors.length) throw new ApiError(errors.join(" "));
  return out;
}

export async function createEvent(body) {
  const v = validateEventInput(body);
  const res = await db.query(
    `INSERT INTO events (title, description, starts_at, location, capacity)
     VALUES ($1, $2, $3, $4, $5) RETURNING *`,
    [v.title, v.description ?? "", v.starts_at, v.location, v.capacity]
  );
  return { ...res.rows[0], yes_count: 0 };
}

export async function updateEvent(id, body) {
  assertUuid(id);
  const existing = await getEvent(id);
  if (!existing) throw new ApiError("Event not found.", 404);
  const v = validateEventInput(body, { partial: true });
  if ("capacity" in v && v.capacity < Number(existing.yes_count)) {
    throw new ApiError(
      `Capacity cannot be lower than the ${existing.yes_count} existing yes RSVP(s).`
    );
  }
  const merged = { ...existing, ...v };
  const res = await db.query(
    `UPDATE events
     SET title = $2, description = $3, starts_at = $4, location = $5, capacity = $6, updated_at = now()
     WHERE id = $1 RETURNING *`,
    [id, merged.title, merged.description, merged.starts_at, merged.location, merged.capacity]
  );
  const row = res.rows[0];
  return { ...row, yes_count: existing.yes_count };
}

export async function deleteEvent(id) {
  assertUuid(id);
  const res = await db.query(
    "DELETE FROM events WHERE id = $1 RETURNING id",
    [id]
  );
  if (!res.rows.length) throw new ApiError("Event not found.", 404);
  return res.rows[0];
}

function validateRsvpInput(body) {
  const errors = [];
  const name = String(body.attendeeName ?? "").trim();
  const email = String(body.attendeeEmail ?? "").trim().toLowerCase();
  const status = body.status;

  if (!name) errors.push("Please enter your name.");
  else if (name.length > 100) errors.push("Name must be 100 characters or fewer.");

  if (!email) errors.push("Please enter your email address.");
  else if (email.length > 200 || !EMAIL_RE.test(email)) errors.push("Please enter a valid email address.");

  if (status !== "yes" && status !== "no") errors.push("RSVP status must be yes or no.");

  if (errors.length) throw new ApiError(errors.join(" "));
  return { name, email, status };
}

export async function upsertRsvp(eventId, body) {
  assertUuid(eventId);
  const event = await getEvent(eventId);
  if (!event) throw new ApiError("Event not found.", 404);

  const { name, email, status } = validateRsvpInput(body);

  const existingRes = await db.query(
    "SELECT id, status, edit_token FROM rsvps WHERE event_id = $1 AND attendee_email = $2",
    [eventId, email]
  );
  const existing = existingRes.rows[0];

  // Knowing someone's email must not let you change their RSVP.
  if (existing && String(body.editToken ?? "") !== existing.edit_token) {
    throw new ApiError(
      "Someone has already RSVP'd with this email. You can only change an RSVP from the browser it was made in.",
      409
    );
  }

  if (status === "yes" && event.yes_count >= event.capacity) {
    const alreadyYes = existing && existing.status === "yes";
    if (!alreadyYes) {
      throw new ApiError(
        `Sorry, ${event.title} is full (${event.yes_count} of ${event.capacity} spots taken).`,
        409
      );
    }
  }

  const res = await db.query(
    `INSERT INTO rsvps (event_id, attendee_name, attendee_email, status)
     VALUES ($1, $2, $3, $4)
     ON CONFLICT (event_id, attendee_email)
     DO UPDATE SET attendee_name = EXCLUDED.attendee_name,
                   status = EXCLUDED.status,
                   updated_at = now()
     RETURNING *`,
    [eventId, name, email, status]
  );
  return res.rows[0];
}

export async function deleteRsvp(eventId, rsvpId, editToken) {
  assertUuid(eventId, "RSVP");
  if (!UUID_RE.test(rsvpId)) throw new ApiError("RSVP not found.", 404);
  if (!UUID_RE.test(String(editToken ?? ""))) {
    throw new ApiError("You can only remove your own RSVP.", 403);
  }
  const res = await db.query(
    "DELETE FROM rsvps WHERE id = $1 AND event_id = $2 AND edit_token = $3 RETURNING id",
    [rsvpId, eventId, editToken]
  );
  if (!res.rows.length) throw new ApiError("RSVP not found or not yours.", 404);
  return res.rows[0];
}
