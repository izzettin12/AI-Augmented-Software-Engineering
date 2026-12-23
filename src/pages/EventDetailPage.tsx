import { useEffect, useState } from "react";
import { Link, useRouter } from "@/router";
import {
  fetchEvent,
  fetchRsvps,
  submitRsvp,
  deleteRsvp,
  type EventRow,
  type Rsvp,
} from "@/lib/api";
import { formatDateTime, isPast, spotsRemaining, isValidEmail } from "@/lib/format";
import {
  ArrowLeft,
  CalendarDays,
  MapPin,
  Users,
  CheckCircle2,
  XCircle,
  Mail,
  Trash2,
  Loader2,
} from "lucide-react";

interface FormData {
  attendeeName: string;
  attendeeEmail: string;
}

export function EventDetailPage({ id }: { id: string }) {
  const [event, setEvent] = useState<EventRow | null>(null);
  const [rsvps, setRsvps] = useState<Rsvp[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const [form, setForm] = useState<FormData>({ attendeeName: "", attendeeEmail: "" });
  const [fieldErrors, setFieldErrors] = useState<Partial<FormData>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [myRsvpId, setMyRsvpId] = useState("");

  const refresh = async () => {
    try {
      const [ev, list] = await Promise.all([fetchEvent(id), fetchRsvps(id)]);
      setEvent(ev);
      setRsvps(list);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load this event.");
    }
  };

  useEffect(() => {
    setEvent(null);
    setRsvps(null);
    setLoadError("");
    setForm({ attendeeName: "", attendeeEmail: "" });
    setFieldErrors({});
    setSubmitError("");
    setSuccessMsg("");
    setMyRsvpId(sessionStorage.getItem(`rsvp_${id}`) ?? "");
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const validate = (): boolean => {
    const errors: Partial<FormData> = {};
    if (!form.attendeeName.trim()) errors.attendeeName = "Please enter your name.";
    if (!form.attendeeEmail.trim()) {
      errors.attendeeEmail = "Please enter your email address.";
    } else if (!isValidEmail(form.attendeeEmail)) {
      errors.attendeeEmail = "That email address doesn't look right. Please check it.";
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (status: "yes" | "no") => {
    setSuccessMsg("");
    setSubmitError("");
    if (!validate()) return;
    setSubmitting(true);
    try {
      const rsvp = await submitRsvp(id, {
        attendeeName: form.attendeeName.trim(),
        attendeeEmail: form.attendeeEmail.trim().toLowerCase(),
        status,
      });
      setMyRsvpId(rsvp.id);
      sessionStorage.setItem(`rsvp_${id}`, rsvp.id);
      setSuccessMsg(
        status === "yes"
          ? "You're going. See you there!"
          : "Your RSVP has been noted as 'can't make it'."
      );
      await refresh();
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Could not save your RSVP. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRemoveRsvp = async () => {
    if (!myRsvpId) return;
    setSubmitting(true);
    setSubmitError("");
    try {
      await deleteRsvp(id, myRsvpId);
      sessionStorage.removeItem(`rsvp_${id}`);
      setMyRsvpId("");
      setSuccessMsg("Your RSVP has been removed.");
      await refresh();
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Could not remove your RSVP.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loadError) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <p className="text-rose-600 font-medium">{loadError}</p>
        <Link href="/" className="mt-4 inline-flex items-center gap-2 text-teal-700 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to all events
        </Link>
      </div>
    );
  }

  if (!event || rsvps === null) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16">
        <div className="h-64 animate-pulse rounded-2xl bg-white/60" />
      </div>
    );
  }

  const yesCount = Number(event.yes_count);
  const remaining = spotsRemaining(event.capacity, yesCount);
  const isFull = remaining === 0;
  const past = isPast(event.starts_at);
  const myRsvp = rsvps.find((r) => r.id === myRsvpId) ?? null;
  const goingRsvps = rsvps.filter((r) => r.status === "yes");

  return (
    <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
      <Link
        href="/"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-teal-700"
      >
        <ArrowLeft className="h-4 w-4" /> All events
      </Link>

      <div className="mt-4 rounded-2xl bg-white p-8 shadow-sm ring-1 ring-slate-200">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900">{event.title}</h1>
            {event.description && (
              <p className="mt-3 whitespace-pre-line text-slate-600">{event.description}</p>
            )}
          </div>
          <span
            className={`rounded-full px-3 py-1 text-sm font-semibold ${
              isFull
                ? "bg-rose-100 text-rose-700"
                : "bg-emerald-100 text-emerald-700"
            }`}
          >
            {isFull ? "Event full" : `${yesCount} / ${event.capacity} going`}
          </span>
        </div>

        <div className="mt-6 space-y-2 text-sm text-slate-600">
          <p className="flex items-center gap-2">
            <CalendarDays className="h-4 w-4 text-teal-600" />
            {formatDateTime(event.starts_at)}
            {past && <span className="text-xs font-medium text-slate-400">(this event has ended)</span>}
          </p>
          <p className="flex items-center gap-2">
            <MapPin className="h-4 w-4 text-teal-600" />
            {event.location}
          </p>
          <p className="flex items-center gap-2">
            <Users className="h-4 w-4 text-teal-600" />
            {isFull
              ? "All spots are taken"
              : `${remaining} ${remaining === 1 ? "spot" : "spots"} still available`}
          </p>
        </div>
      </div>

      <div className="mt-6 rounded-2xl bg-white p-8 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-xl font-semibold text-slate-900">RSVP to this event</h2>

        {myRsvp && (
          <div className="mt-4 flex items-center justify-between gap-3 rounded-lg bg-teal-50 px-4 py-3 text-sm text-teal-800">
            <span>
              You RSVP'd <strong>{myRsvp.status === "yes" ? "yes" : "no"}</strong> as{" "}
              {myRsvp.attendee_name} ({myRsvp.attendee_email}).
            </span>
            <button
              type="button"
              onClick={handleRemoveRsvp}
              disabled={submitting}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium text-rose-600 hover:bg-rose-50 disabled:opacity-50"
            >
              <Trash2 className="h-3.5 w-3.5" /> Remove
            </button>
          </div>
        )}

        {successMsg && (
          <div className="mt-4 flex items-center gap-2 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            <CheckCircle2 className="h-4 w-4" /> {successMsg}
          </div>
        )}
        {submitError && (
          <div className="mt-4 flex items-center gap-2 rounded-lg bg-rose-50 px-4 py-3 text-sm text-rose-700">
            <XCircle className="h-4 w-4" /> {submitError}
          </div>
        )}

        <form
          className="mt-5 space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            handleSubmit("yes");
          }}
        >
          <div>
            <label htmlFor="attendeeName" className="block text-sm font-medium text-slate-700">
              Your name <span className="text-rose-500">*</span>
            </label>
            <input
              id="attendeeName"
              type="text"
              value={form.attendeeName}
              onChange={(e) => setForm((f) => ({ ...f, attendeeName: e.target.value }))}
              maxLength={100}
              className={`mt-1 w-full rounded-lg border px-3 py-2.5 text-sm outline-none transition focus:ring-2 focus:ring-teal-500 ${
                fieldErrors.attendeeName ? "border-rose-400" : "border-slate-300"
              }`}
              placeholder="Jane Doe"
            />
            {fieldErrors.attendeeName && (
              <p className="mt-1 text-sm text-rose-600">{fieldErrors.attendeeName}</p>
            )}
          </div>

          <div>
            <label htmlFor="attendeeEmail" className="block text-sm font-medium text-slate-700">
              Email address <span className="text-rose-500">*</span>
            </label>
            <div className="relative mt-1">
              <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                id="attendeeEmail"
                type="text"
                value={form.attendeeEmail}
                onChange={(e) => setForm((f) => ({ ...f, attendeeEmail: e.target.value }))}
                maxLength={200}
                className={`w-full rounded-lg border py-2.5 pl-9 pr-3 text-sm outline-none transition focus:ring-2 focus:ring-teal-500 ${
                  fieldErrors.attendeeEmail ? "border-rose-400" : "border-slate-300"
                }`}
                placeholder="jane@example.com"
              />
            </div>
            {fieldErrors.attendeeEmail && (
              <p className="mt-1 text-sm text-rose-600">{fieldErrors.attendeeEmail}</p>
            )}
            <p className="mt-1 text-xs text-slate-500">
              Already RSVP'd with this email? Submitting again updates your response.
            </p>
          </div>

          {isFull && !myRsvp && (
            <div className="rounded-lg bg-amber-50 px-4 py-3 text-sm text-amber-800">
              This event is at full capacity — you can still let the host know you can't make it.
            </div>
          )}

          <div className="flex flex-wrap gap-3 pt-1">
            <button
              type="submit"
              disabled={submitting || (isFull && myRsvp?.status !== "yes")}
              className="inline-flex items-center gap-2 rounded-lg bg-teal-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
              Yes, I'll be there
            </button>
            <button
              type="button"
              onClick={() => handleSubmit("no")}
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-6 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
            >
              Can't make it
            </button>
          </div>
        </form>
      </div>

      <div className="mt-6 rounded-2xl bg-white p-8 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-xl font-semibold text-slate-900">
          Who's going <span className="text-slate-400 font-normal">({goingRsvps.length})</span>
        </h2>
        {goingRsvps.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">
            No one has RSVP'd yes yet. Be the first!
          </p>
        ) : (
          <ul className="mt-4 divide-y divide-slate-100">
            {goingRsvps.map((r) => (
              <li key={r.id} className="flex items-center gap-3 py-3">
                <span className="flex h-9 w-9 items-center justify-center rounded-full bg-teal-100 text-sm font-semibold text-teal-700">
                  {r.attendee_name
                    .split(" ")
                    .map((p) => p[0])
                    .slice(0, 2)
                    .join("")
                    .toUpperCase()}
                </span>
                <div>
                  <p className="text-sm font-medium text-slate-800">{r.attendee_name}</p>
                  <p className="text-xs text-slate-500">{r.attendee_email}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
