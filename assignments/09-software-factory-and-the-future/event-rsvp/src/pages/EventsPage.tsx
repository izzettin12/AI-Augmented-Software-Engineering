import { useEffect, useState, useCallback } from "react";
import type { ReactNode } from "react";
import { Link } from "@/router";
import { fetchEvents, deleteEvent, type EventRow } from "@/lib/api";
import { formatDateTime, isPast, spotsRemaining } from "@/lib/format";
import { Plus, CalendarDays, MapPin, Users, Pencil, Trash2, PartyPopper } from "lucide-react";

type DeleteTarget = { id: string; title: string } | null;

function CapacityBadge({ event }: { event: EventRow }) {
  const yes = Number(event.yes_count);
  const remaining = spotsRemaining(event.capacity, yes);
  if (remaining === 0) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-100 px-3 py-1 text-sm font-semibold text-rose-700">
        Event full
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 text-sm font-semibold text-emerald-700">
      <Users className="h-3.5 w-3.5" />
      {yes} / {event.capacity} going
    </span>
  );
}

function DeleteDialog({
  target,
  onClose,
}: {
  target: NonNullable<DeleteTarget>;
  onClose: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const handleDelete = async () => {
    setBusy(true);
    setError("");
    try {
      await deleteEvent(target.id);
      window.location.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete this event. Please try again.");
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
        <h3 className="text-lg font-semibold text-slate-900">Delete event</h3>
        <p className="mt-2 text-slate-600">
          Are you sure you want to delete <span className="font-medium">{target.title}</span>? All RSVPs
          for it will be removed too. This cannot be undone.
        </p>
        {error && (
          <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>
        )}
        <div className="mt-5 flex justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleDelete}
            disabled={busy}
            className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
          >
            {busy ? "Deleting..." : "Delete event"}
          </button>
        </div>
      </div>
    </div>
  );
}

export function EventsPage() {
  const [events, setEvents] = useState<EventRow[] | null>(null);
  const [error, setError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<DeleteTarget>(null);

  const load = useCallback(async () => {
    try {
      setError("");
      setEvents(await fetchEvents());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load events.");
      setEvents([]);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  let content: ReactNode;
  if (events === null) {
    content = (
      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {[...Array(3)].map((_, i) => (
          <div key={i} className="h-48 animate-pulse rounded-2xl bg-white/60" />
        ))}
      </div>
    );
  } else if (error) {
    content = (
      <div className="rounded-2xl bg-rose-50 p-8 text-center text-rose-700">
        <p className="font-medium">{error}</p>
        <button
          onClick={load}
          className="mt-4 rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700"
        >
          Try again
        </button>
      </div>
    );
  } else if (events.length === 0) {
    content = (
      <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-white/50 p-12 text-center">
        <PartyPopper className="mx-auto h-12 w-12 text-teal-600" />
        <h2 className="mt-4 text-xl font-semibold text-slate-900">No events yet</h2>
        <p className="mt-2 text-slate-600">
          Create your first event and start collecting RSVPs in minutes.
        </p>
        <Link
          href="/events/new"
          className="mt-6 inline-flex items-center gap-2 rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-700"
        >
          <Plus className="h-4 w-4" />
          Create your first event
        </Link>
      </div>
    );
  } else {
    content = (
      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {events.map((ev) => {
          const past = isPast(ev.starts_at);
          return (
            <div
              key={ev.id}
              className="group relative flex flex-col rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200 transition hover:shadow-md hover:ring-teal-300"
            >
              <div className="flex items-start justify-between gap-3">
                <h3 className="text-lg font-semibold leading-snug text-slate-900">
                  <Link href={`/events/${ev.id}`} className="hover:text-teal-700 transition-colors">
                    {ev.title}
                  </Link>
                </h3>
                <CapacityBadge event={ev} />
              </div>
              {ev.description && (
                <p className="mt-2 line-clamp-2 text-sm text-slate-600">{ev.description}</p>
              )}
              <div className="mt-4 space-y-1.5 text-sm text-slate-500">
                <p className="flex items-center gap-2">
                  <CalendarDays className="h-4 w-4 text-teal-600" />
                  {formatDateTime(ev.starts_at)}
                  {past && <span className="text-xs font-medium text-slate-400">(past)</span>}
                </p>
                <p className="flex items-center gap-2">
                  <MapPin className="h-4 w-4 text-teal-600" />
                  {ev.location}
                </p>
              </div>
              <div className="mt-5 flex gap-2 border-t border-slate-100 pt-4">
                <Link
                  href={`/events/${ev.id}`}
                  className="flex-1 rounded-lg bg-teal-600 px-3 py-2 text-center text-sm font-semibold text-white transition hover:bg-teal-700"
                >
                  View & RSVP
                </Link>
                <Link
                  href={`/events/${ev.id}/edit`}
                  aria-label={`Edit ${ev.title}`}
                  className="rounded-lg p-2 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
                >
                  <Pencil className="h-4 w-4" />
                </Link>
                <button
                  type="button"
                  onClick={() => setDeleteTarget({ id: ev.id, title: ev.title })}
                  aria-label={`Delete ${ev.title}`}
                  className="rounded-lg p-2 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">Events</h1>
          <p className="mt-1 text-slate-600">
            Browse upcoming events and save your spot.
          </p>
        </div>
        <Link
          href="/events/new"
          className="inline-flex items-center gap-2 rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-700"
        >
          <Plus className="h-4 w-4" />
          Create event
        </Link>
      </div>
      <div className="mt-8">{content}</div>
      {deleteTarget && <DeleteDialog target={deleteTarget} onClose={() => setDeleteTarget(null)} />}
    </div>
  );
}
