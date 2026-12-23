import { RouterProvider, useRouter } from "@/router";
import { Header } from "@/components/Header";
import { EventsPage } from "@/pages/EventsPage";
import { EventDetailPage } from "@/pages/EventDetailPage";
import { EventFormPage } from "@/pages/EventFormPage";

function Routes() {
  const { path } = useRouter();

  if (path === "/" || path === "/events") return <EventsPage />;
  if (path === "/events/new") return <EventFormPage />;

  const detailMatch = path.match(/^\/events\/([^/]+)$/);
  if (detailMatch) return <EventDetailPage id={detailMatch[1]} />;

  const editMatch = path.match(/^\/events\/([^/]+)\/edit$/);
  if (editMatch) return <EventFormPage id={editMatch[1]} />;

  return (
    <div className="mx-auto max-w-xl px-4 py-24 text-center">
      <h1 className="text-4xl font-bold text-slate-900">404</h1>
      <p className="mt-2 text-slate-600">We couldn't find that page.</p>
      <a
        href="/"
        onClick={(e) => {
          e.preventDefault();
          window.history.pushState({}, "", "/");
          window.dispatchEvent(new PopStateEvent("popstate"));
        }}
        className="mt-6 inline-block rounded-lg bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-700"
      >
        Back to events
      </a>
    </div>
  );
}

export default function App() {
  return (
    <RouterProvider>
      <div className="min-h-screen bg-gradient-to-b from-slate-50 to-slate-100 text-slate-900">
        <Header />
        <main>
          <Routes />
        </main>
        <footer className="border-t border-slate-200 py-6 text-center text-sm text-slate-400">
          Built with Gatherly — events made simple.
        </footer>
      </div>
    </RouterProvider>
  );
}
