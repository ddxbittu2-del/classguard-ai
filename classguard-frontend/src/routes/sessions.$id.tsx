import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { api, getToken, isNetworkError } from "@/lib/api";
import { AppHeader } from "@/components/AppHeader";

export const Route = createFileRoute("/sessions/$id")({
  ssr: false,
  head: () => ({ meta: [{ title: "Session Detail — ClassGuard AI" }] }),
  component: SessionDetailPage,
});

type Severity = "HIGH" | "MEDIUM" | "LOW";

type SessionDetail = {
  id: string;
  name?: string;
  created_at?: string;
  duration?: string | number;
  transcript?: Array<{ ts?: string; text: string; flagged?: boolean }>;
  alerts?: Array<{ ts?: string; sentence: string; reason: string; severity: Severity }>;
  stats?: { sentence_count?: number; flag_count?: number; clear_count?: number };
  sentence_count?: number;
  flag_count?: number;
  clear_count?: number;
};

function loadLocal(id: string): SessionDetail | null {
  try {
    const raw = localStorage.getItem("cg_sessions");
    if (!raw) return null;
    const list = JSON.parse(raw) as SessionDetail[];
    return list.find((s) => s.id === id) ?? null;
  } catch {
    return null;
  }
}

function SessionDetailPage() {
  const { id } = Route.useParams();
  const navigate = useNavigate();
  const [data, setData] = useState<SessionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!getToken()) { navigate({ to: "/login" }); return; }
    api.get(`/sessions/${id}`)
      .then(({ data }) => setData(data))
      .catch((e) => {
        if (isNetworkError(e)) {
          const local = loadLocal(id);
          if (local) setData(local);
          else setError("Session not found.");
        } else {
          setError(e?.message ?? "Failed to load session");
        }
      })
      .finally(() => setLoading(false));
  }, [id, navigate]);

  function exportPdf() { window.print(); }

  const sentCount = data?.stats?.sentence_count ?? data?.sentence_count ?? data?.transcript?.length ?? 0;
  const flagCount = data?.stats?.flag_count ?? data?.flag_count ?? data?.alerts?.length ?? 0;
  const clearCount = data?.stats?.clear_count ?? data?.clear_count ?? Math.max(0, sentCount - flagCount);

  return (
    <div className="min-h-screen">
      <AppHeader />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6">
        <div className="mb-4">
          <Link to="/sessions" className="text-sm text-muted-foreground hover:text-foreground">← Back to sessions</Link>
        </div>

        {loading ? (
          <div className="cg-card p-10 text-center text-muted-foreground">Loading…</div>
        ) : error || !data ? (
          <div className="cg-card p-10 text-center text-[color:var(--color-danger)]">{error ?? "Session not found."}</div>
        ) : (
          <>
            <div className="flex flex-wrap items-end justify-between gap-3 mb-5">
              <div>
                <h1 className="text-2xl font-bold">{data.name ?? "Untitled session"}</h1>
                <p className="text-sm text-muted-foreground">
                  {data.created_at ? new Date(data.created_at).toLocaleString() : ""} · Duration {data.duration ?? "—"}
                </p>
              </div>
              <button onClick={exportPdf} className="cg-btn">Export as PDF</button>
            </div>

            <section className="grid gap-4 grid-cols-3 mb-6">
              <Stat label="Sentences" value={sentCount} color="text-[color:var(--color-primary)]" />
              <Stat label="Flags" value={flagCount} color="text-[color:var(--color-danger)]" />
              <Stat label="Clear" value={clearCount} color="text-[color:var(--color-success)]" />
            </section>

            <section className="grid gap-6 lg:grid-cols-2">
              <div className="cg-card p-5">
                <h2 className="font-semibold mb-3">📝 Transcript</h2>
                <div className="bg-[color:var(--color-surface)] rounded-lg p-3 max-h-[500px] overflow-y-auto">
                  {(data.transcript ?? []).length === 0 ? (
                    <p className="text-sm text-muted-foreground">No transcript.</p>
                  ) : (
                    <ul className="space-y-2 text-sm">
                      {data.transcript!.map((l, i) => (
                        <li
                          key={i}
                          className={`rounded-md px-3 py-2 border-l-4 ${
                            l.flagged
                              ? "bg-[color:var(--color-danger)]/10 border-[color:var(--color-danger)]"
                              : "bg-[color:var(--color-card)] border-transparent"
                          }`}
                        >
                          {l.ts && <span className="text-muted-foreground text-xs mr-2 font-mono">{l.ts}</span>}
                          {l.text}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>

              <div className="cg-card p-5">
                <h2 className="font-semibold mb-3">🚨 Alerts</h2>
                <div className="max-h-[500px] overflow-y-auto pr-1">
                  {(data.alerts ?? []).length === 0 ? (
                    <p className="text-sm text-muted-foreground">No alerts in this session.</p>
                  ) : (
                    <ul className="space-y-3">
                      {data.alerts!.map((a, i) => (
                        <li
                          key={i}
                          className={`rounded-lg p-3 border-l-4 bg-[color:var(--color-surface)] border border-[color:var(--color-border)] ${
                            a.severity === "HIGH"
                              ? "border-l-[color:var(--color-danger)]"
                              : a.severity === "MEDIUM"
                              ? "border-l-[color:var(--color-warning)]"
                              : "border-l-[color:var(--color-success)]"
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <span className="text-xs font-bold">{a.severity}</span>
                            {a.ts && <span className="text-xs text-muted-foreground font-mono">{a.ts}</span>}
                          </div>
                          <p className="italic text-sm mb-1">"{a.sentence}"</p>
                          <p className="text-xs text-muted-foreground">{a.reason}</p>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  );
}

function Stat({ label, value, color }: { label: string; value: number | string; color: string }) {
  return (
    <div className="cg-card p-4">
      <div className="text-xs text-muted-foreground mb-1">{label}</div>
      <div className={`text-2xl font-bold ${color}`}>{value}</div>
    </div>
  );
}
