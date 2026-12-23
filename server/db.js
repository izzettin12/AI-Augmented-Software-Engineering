import { PGlite } from "@electric-sql/pglite";

export const db = new PGlite("./pgdata");

export async function initDb() {
  await db.exec(`
    CREATE TABLE IF NOT EXISTS events (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      title text NOT NULL,
      description text,
      starts_at timestamptz NOT NULL,
      location text NOT NULL,
      capacity integer NOT NULL CHECK (capacity > 0),
      created_at timestamptz NOT NULL DEFAULT now(),
      updated_at timestamptz NOT NULL DEFAULT now()
    );
  `);
  await db.exec(`
    CREATE TABLE IF NOT EXISTS rsvps (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      event_id uuid NOT NULL REFERENCES events(id) ON DELETE CASCADE,
      attendee_name text NOT NULL,
      attendee_email text NOT NULL,
      status text NOT NULL CHECK (status IN ('yes', 'no')),
      created_at timestamptz NOT NULL DEFAULT now(),
      updated_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE (event_id, attendee_email)
    );
  `);
  await db.exec(
    "CREATE INDEX IF NOT EXISTS idx_rsvps_event_id ON rsvps(event_id);"
  );
}
