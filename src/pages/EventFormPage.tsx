import { useState, useEffect } from "react";
import { Link, useRouter } from "@/router";
import { createEvent, updateEvent, fetchEvent, type EventRow } from "@/lib/api";
import { toDateInputValue } from "@/lib/format";
import { ArrowLeft, Loader2 } from "lucide-react";

interface FormValues {
  title: string;
  description: string;
  startsAt: string;
  location: string;
  capacity: string;
}

const emptyForm: FormValues = {
  title: "",
  description: "",
  startsAt: "",
  location: "",
  capacity: "",
};

function validate(values: FormValues): Partial<Record<keyof FormValues, string>> {
  const errors: Partial<Record<keyof FormValues, string>> = {};
  if (!values.title.trim()) errors.title = "Please give your event a title.";
  if (!values.startsAt) {
    errors.startsAt = "Please pick a date and time.";
  } else if (Number.isNaN(new Date(values.startsAt).getTime())) {
    errors.startsAt = "That date and time doesn't look valid.";
  }
  if (!values.location.trim()) errors.location = "Where is this event happening?";
  if (!values.capacity.trim()) {
    errors.capacity = "Please set a capacity.";
  } else {
    const c = Number(values.capacity);
    if (!Number.isInteger(c) || c < 1) {
      errors.capacity = "Capacity must be a whole number of at least 1.";
    } else if (c > 100000) {
      errors.capacity = "Capacity must be 100000 or fewer.";
    }
  }
  return errors;
}

export function EventFormPage({ id }: { id?: string }) {
  const isEdit = Boolean(id);
  const { navigate } = useRouter();
  const [values, setValues] = useState<FormValues>(emptyForm);
  const [errors, setErrors] = useState<Partial<Record<keyof FormValues, string>>>({});
  const [loading, setLoading] = useState(isEdit);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    if (!id) return;
    let cancelled = false;
    (async () => {
      try {
        const ev: EventRow = await fetchEvent(id);
        if (cancelled) return;
        setValues({
          title: ev.title,
          description: ev.description ?? "",
          startsAt: toDateInputValue(ev.starts_at),
          location: ev.location,
          capacity: String(ev.capacity),
        });
      } catch (err) {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "Could not load this event.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id]);

  const set = (field: keyof FormValues) => (value: string) => {
    setValues((v) => ({ ...v, [field]: value }));
    setErrors((e) => (e[field] ? { ...e, [field]: undefined } : e));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError("");
    const nextErrors = validate(values);
    setErrors(nextErrors);
    if (Object.values(nextErrors).some(Boolean)) return;
    setSaving(true);
    const payload = {
      title: values.title.trim(),
      description: values.description.trim(),
      startsAt: new Date(values.startsAt).toISOString(),
      location: values.location.trim(),
      capacity: Number(values.capacity),
    };
    try {
      if (isEdit) {
        await updateEvent(id!, payload);
        navigate(`/events/${id}`);
      } else {
        const created = await createEvent(payload);
        navigate(`/events/${created.id}`);
      }
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not save this event. Please try again.");
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16">
        <div className="h-72 animate-pulse rounded-2xl bg-white/60" />
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16 text-center">
        <p className="font-medium text-rose-600">{loadError}</p>
        <Link href="/" className="mt-4 inline-flex items-center gap-2 text-teal-700 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to all events
        </Link>
      </div>
    );
  }

  const inputClass = (bad?: string) =>
    `mt-1 w-full rounded-lg border px-3 py-2.5 text-sm outline-none transition focus:ring-2 focus:ring-teal-500 ${
      bad ? "border-rose-400" : "border-slate-300"
    }`;

  return (
    <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6">
      <Link
        href={isEdit ? `/events/${id}` : "/"}
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-teal-700"
      >
        <ArrowLeft className="h-4 w-4" />
        {isEdit ? "Back to event" : "All events"}
      </Link>

      <div className="mt-4 rounded-2xl bg-white p-8 shadow-sm ring-1 ring-slate-200">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          {isEdit ? "Edit event" : "Create a new event"}
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          {isEdit
            ? "Update the details below and save your changes."
            : "Fill in the details below. All fields except the description are required."}
        </p>

        {formError && (
          <div className="mt-4 rounded-lg bg-rose-50 px-4 py-3 text-sm text-rose-700">{formError}</div>
        )}

        <form className="mt-6 space-y-5" onSubmit={handleSubmit} noValidate>
          <div>
            <label htmlFor="title" className="block text-sm font-medium text-slate-700">
              Event title <span className="text-rose-500">*</span>
            </label>
            <input
              id="title"
              type="text"
              value={values.title}
              onChange={(e) => set("title")(e.target.value)}
              maxLength={200}
              className={inputClass(errors.title)}
              placeholder="Summer Rooftop Party"
            />
            {errors.title && <p className="mt-1 text-sm text-rose-600">{errors.title}</p>}
          </div>

          <div>
            <label htmlFor="description" className="block text-sm font-medium text-slate-700">
              Description
            </label>
            <textarea
              id="description"
              value={values.description}
              onChange={(e) => set("description")(e.target.value)}
              maxLength={2000}
              rows={4}
              className={inputClass(errors.description)}
              placeholder="Tell people what to expect..."
            />
            {errors.description && <p className="mt-1 text-sm text-rose-600">{errors.description}</p>}
          </div>

          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label htmlFor="startsAt" className="block text-sm font-medium text-slate-700">
                Date &amp; time <span className="text-rose-500">*</span>
              </label>
              <input
                id="startsAt"
                type="datetime-local"
                value={values.startsAt}
                onChange={(e) => set("startsAt")(e.target.value)}
                className={inputClass(errors.startsAt)}
              />
              {errors.startsAt && <p className="mt-1 text-sm text-rose-600">{errors.startsAt}</p>}
            </div>
            <div>
              <label htmlFor="capacity" className="block text-sm font-medium text-slate-700">
                Capacity <span className="text-rose-500">*</span>
              </label>
              <input
                id="capacity"
                type="number"
                min={1}
                step={1}
                value={values.capacity}
                onChange={(e) => set("capacity")(e.target.value)}
                className={inputClass(errors.capacity)}
                placeholder="50"
              />
              {errors.capacity && <p className="mt-1 text-sm text-rose-600">{errors.capacity}</p>}
            </div>
          </div>

          <div>
            <label htmlFor="location" className="block text-sm font-medium text-slate-700">
              Location <span className="text-rose-500">*</span>
            </label>
            <input
              id="location"
              type="text"
              value={values.location}
              onChange={(e) => set("location")(e.target.value)}
              maxLength={300}
              className={inputClass(errors.location)}
              placeholder="123 Main St, Springfield"
            />
            {errors.location && <p className="mt-1 text-sm text-rose-600">{errors.location}</p>}
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => navigate(isEdit ? `/events/${id}` : "/")}
              className="rounded-lg px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-lg bg-teal-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-700 disabled:opacity-60"
            >
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              {isEdit ? "Save changes" : "Create event"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
