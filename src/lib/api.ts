const BASE = "/api";

export interface EventRow {
  id: string;
  title: string;
  description: string;
  starts_at: string;
  location: string;
  capacity: number;
  created_at: string;
  updated_at: string;
  yes_count: number | string;
}

export interface Rsvp {
  id: string;
  event_id: string;
  attendee_name: string;
  attendee_email: string;
  status: "yes" | "no";
  created_at: string;
  updated_at: string;
}

export interface EventInput {
  title: string;
  description: string;
  startsAt: string;
  location: string;
  capacity: number;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new Error("Could not reach the server. Please check your connection and try again.");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const message =
      body && typeof body === "object" && "error" in body && typeof body.error === "string"
        ? body.error
        : `Request failed (${res.status}).`;
    throw new Error(message);
  }
  return body as T;
}

export const fetchEvents = () => request<EventRow[]>("/events");
export const fetchEvent = (id: string) => request<EventRow>(`/events/${id}`);
export const fetchRsvps = (id: string) => request<Rsvp[]>(`/events/${id}/rsvps`);
export const createEvent = (input: EventInput) =>
  request<EventRow>("/events", { method: "POST", body: JSON.stringify(input) });
export const updateEvent = (id: string, input: Partial<EventInput>) =>
  request<EventRow>(`/events/${id}`, { method: "PUT", body: JSON.stringify(input) });
export const deleteEvent = (id: string) =>
  request<{ id: string }>(`/events/${id}`, { method: "DELETE" });
export const submitRsvp = (
  eventId: string,
  input: { attendeeName: string; attendeeEmail: string; status: "yes" | "no" }
) =>
  request<Rsvp>(`/events/${eventId}/rsvps`, {
    method: "POST",
    body: JSON.stringify(input),
  });
export const deleteRsvp = (eventId: string, rsvpId: string) =>
  request<{ id: string }>(`/events/${eventId}/rsvps/${rsvpId}`, { method: "DELETE" });
