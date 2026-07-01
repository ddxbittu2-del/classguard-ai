import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { api, getToken, isNetworkError } from "@/lib/api";
import { AppHeader } from "@/components/AppHeader";

export const Route = createFileRoute("/sessions/")({
  ssr: false,
  head: () => ({ meta: [{ title: "Sessions — ClassGuard AI" }] }),
  component: SessionsPage,
});

type SessionRow = {
  id: string;
  name?: string;
  created_at?: string;
  date?: string;
  duration?: string | number;
  sentence_count?: number;
  flag_count?: number;
};

function loadLocalSessions(): SessionRow[] {
  try {
    const raw = localStorage.getItem("cg_sessions");
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

function SessionsPage() {
  const navigate = useNavigate();
  const [rows, setRows] = useState<SessionRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [demoMode, setDemoMode] = useState(false);

  useEffect(() => {
    if (!getToken()) { navigate({ to: "/login" }); return; }
    api.get("/sessions")
      .then(({ data }) => {
        const list: SessionRow[] = Array.isArray(data) ? data : data?.sessions ?? [];
        setRows(list);
      })
      .catch((e) => {
        if (isNetworkError(e)) {
          setDemoMode(true);
          setRows(loadLocalSessions());
        }
      })
      .finally(() => setLoading(false));
  }, [navigate]);

  return (
    <div className="min-h-screen">
      <AppHeader />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h1 className="text-2xl font-bold">Sessions History</h1>
            <p className="text-sm text-muted-foreground">All past monitoring sessions.</p>
          </div>
          <Link to="/dashboard" className="cg-btn">+ New Session</Link>
        </div>

        {demoMode && (
          <div className="cg-card p-3 mb-4 border-[color:var(--color-warning)]/40 bg-[color:var(--color-warning)]/10 text-sm">
            <strong className="text-[color:var(--color-warning)]">Demo mode:</strong>
            <span className="text-muted-foreground ml-1">Showing sessions saved locally on this device.</span>
          </div>
        )}

        <div className="cg-card overflow-hidden">
          {loading ? (
            <div className="p-10 text-center text-muted-foreground">Loading…</div>
          ) : rows.length === 0 ? (
            <div className="p-10 text-center text-muted-foreground">
              No sessions yet. Start one from the dashboard.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-[color:var(--color-surface)] text-left text-xs uppercase text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3">Session Name</th>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Duration</th>
                    <th className="px-4 py-3">Sentences</th>
                    <th className="px-4 py-3">Flags</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.id} className="border-t border-[color:var(--color-border)] hover:bg-[color:var(--color-accent)]/40">
                      <td className="px-4 py-3 font-medium">{r.name ?? "Untitled"}</td>
                      <td className="px-4 py-3 text-muted-foreground">
                        {r.date ?? (r.created_at ? new Date(r.created_at).toLocaleString() : "—")}
                      </td>
                      <td className="px-4 py-3">{r.duration ?? "—"}</td>
                      <td className="px-4 py-3">{r.sentence_count ?? 0}</td>
                      <td className="px-4 py-3">
                        <span className="text-[color:var(--color-danger)] font-semibold">{r.flag_count ?? 0}</span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Link to="/sessions/$id" params={{ id: r.id }} className="cg-btn-ghost text-xs">View</Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
