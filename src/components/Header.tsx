import { CalendarDays, MapPin } from "lucide-react";

export function Header() {
  return (
    <header className="border-b border-slate-200 bg-white/80 backdrop-blur sticky top-0 z-40">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
        <a href="/" className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-teal-500 to-emerald-600 text-white shadow-sm">
            <CalendarDays className="h-5 w-5" />
          </span>
          <span className="text-lg font-bold tracking-tight text-slate-900">
            Gather<span className="text-teal-600">ly</span>
          </span>
        </a>
        <nav className="flex items-center gap-1 text-sm text-slate-500">
          <span className="hidden items-center gap-1.5 sm:flex">
            <MapPin className="h-4 w-4" /> Plan it. Fill it. Love it.
          </span>
        </nav>
      </div>
    </header>
  );
}
