import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useCallback, useEffect, useState } from "react";
import { api, getToken, isNetworkError } from "@/lib/api";
import { AppHeader } from "@/components/AppHeader";

export const Route = createFileRoute("/review")({
  ssr: false,
  head: () => ({ meta: [{ title: "Review Queue — ClassGuard AI" }] }),
  component: ReviewPage,
});

type ReviewItem = {
  id: string;
  session_id: string;
  session_name?: string;
  sentence: string;
  severity?: string;
  categories?: string[];
  confidence?: number;
  reason?: string;
  recommended_action?: string;
  review_status?: string;
  uncertain?: boolean;
  language?: string;
  target?: string;
  timestamp: string;
};

type Analytics = {
  total_sessions: number;
  total_utterances: number;
  total_flags: number;
  flag_rate: number;
  pending_review: number;
  by_severity: Record<string, number>;
  by_category: Record<string, number>;
  by_language: Record<string, number>;
};

const SEV_STYLE: Record<string, string> = {
  CRITICAL: "bg-[color:var(--color-danger)]/25 text-[color:var(--color-danger)] border-[color:var(--color-danger)]",
  HIGH: "bg-[color:var(--color-danger)]/15 text-[color:var(--color-danger)] border-[color:var(--color-danger)]",
  MEDIUM: "bg-[color:var(--color-warning)]/15 text-[color:var(--color-warning)] border-[color:var(--color-warning)]",
  LOW: "bg-[color:var(--color-success)]/15 text-[color:var(--color-success)] border-[color:var(--color-success)]",
};

const STATUSES = ["pending", "confirmed", "dismissed", "escalated", "all"];

function ReviewPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [statusFilter, setStatusFilter] = useState("pending");
  const [loading, setLoading] = useState(true);
  const [offline, setOffline] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([
      api.get(`/moderation/review`, { params: { status: statusFilter } }),
      api.get(`/moderation/analytics`),
    ])
      .then(([r, a]) => {
        setItems(Array.isArray(r.data) ? r.data : []);
        setAnalytics(a.data);
        setOffline(false);
      })
      .catch((e) => {
        if (isNetworkError(e)) setOffline(true);
      })
      .finally(() => setLoading(false));
  }, [statusFilter]);

  useEffect(() => {
    if (!getToken()) { navigate({ to: "/login" }); return; }
    load();
  }, [navigate, load]);

  async function resolve(id: string, action: "approve" | "dismiss" | "escalate") {
    try {
      await api.post(`/moderation/review/${id}/resolve`, { action });
      setItems((prev) => prev.filter((i) => i.id !== id));
      // Refresh analytics counts.
      api.get(`/moderation/analytics`).then(({ data }) => setAnalytics(data)).catch(() => {});
    } catch {
      /* noop */
    }
  }

  return (
    <div className="min-h-screen">
      <AppHeader />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Moderator Review Queue</h1>
          <p className="text-sm text-muted-foreground">
            Human-in-the-loop review of AI-flagged classroom statements.
          </p>
        </div>

        {offline && (
          <div className="cg-card p-3 border-[color:var(--color-warning)]/40 bg-[color:var(--color-warning)]/10 text-sm">
            <strong className="text-[color:var(--color-warning)]">Backend offline.</strong>
            <span className="text-muted-foreground ml-1">Start the API to load the review queue.</span>
          </div>
        )}

        {/* Analytics */}
        {analytics && (
          <section className="grid gap-4 grid-cols-2 lg:grid-cols-5">
            <Stat label="Utterances" value={analytics.total_utterances} />
            <Stat label="Flags" value={analytics.total_flags} accent="danger" />
            <Stat label="Flag rate" value={`${(analytics.flag_rate * 100).toFixed(1)}%`} accent="warning" />
            <Stat label="Pending review" value={analytics.pending_review} accent="warning" />
            <Stat label="Sessions" value={analytics.total_sessions} />
          </section>
        )}

        {/* Severity / category breakdown */}
        {analytics && (analytics.total_flags > 0) && (
          <section className="grid gap-4 md:grid-cols-2">
            <Breakdown title="By severity" data={analytics.by_severity} />
            <Breakdown title="By category" data={analytics.by_category} />
          </section>
        )}

        {/* Filter */}
        <div className="flex items-center gap-2 flex-wrap">
          {STATUSES.map((s) => (
            <button
              key={s}
              onClick={() => setStatusFilter(s)}
              className={statusFilter === s ? "cg-btn text-xs" : "cg-btn-ghost text-xs"}
            >
              {s[0].toUpperCase() + s.slice(1)}
            </button>
          ))}
          <button onClick={load} className="cg-btn-ghost text-xs ml-auto">↻ Refresh</button>
        </div>

        {/* Queue */}
        <div className="space-y-3">
          {loading ? (
            <div className="cg-card p-10 text-center text-muted-foreground">Loading…</div>
          ) : items.length === 0 ? (
            <div className="cg-card p-10 text-center text-muted-foreground">
              Nothing in “{statusFilter}”. The queue is clear. ✅
            </div>
          ) : (
            items.map((it) => (
              <div key={it.id} className="cg-card p-4">
                <div className="flex items-start justify-between gap-3 flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className={`text-xs font-bold px-2 py-0.5 rounded border ${SEV_STYLE[it.severity ?? "MEDIUM"] ?? SEV_STYLE.MEDIUM}`}>
                      {it.severity ?? "—"}
                    </span>
                    {it.uncertain && (
                      <span className="text-xs px-2 py-0.5 rounded bg-[color:var(--color-warning)]/15 text-[color:var(--color-warning)]">uncertain</span>
                    )}
                    {(it.categories ?? []).map((c) => (
                      <span key={c} className="text-xs px-2 py-0.5 rounded bg-[color:var(--color-accent)]/50 text-muted-foreground">{c}</span>
                    ))}
                    {it.language && <span className="text-xs text-muted-foreground">· {it.language}</span>}
                    {typeof it.confidence === "number" && (
                      <span className="text-xs text-muted-foreground">· conf {(it.confidence * 100).toFixed(0)}%</span>
                    )}
                  </div>
                  <span className="text-xs text-muted-foreground font-mono">
                    {it.timestamp ? new Date(it.timestamp).toLocaleString() : ""}
                  </span>
                </div>

                <p className="italic mt-3">“{it.sentence}”</p>
                {it.reason && <p className="text-sm text-muted-foreground mt-1">{it.reason}</p>}
                <div className="flex items-center justify-between gap-2 mt-3 flex-wrap">
                  <span className="text-xs text-muted-foreground">
                    {it.session_name ? `Session: ${it.session_name} · ` : ""}
                    Recommended: <strong>{it.recommended_action ?? "—"}</strong>
                  </span>
                  {(it.review_status === "pending" || statusFilter === "pending") && (
                    <div className="flex gap-2">
                      <button onClick={() => resolve(it.id, "dismiss")} className="cg-btn-ghost text-xs">✕ Dismiss (false positive)</button>
                      <button onClick={() => resolve(it.id, "escalate")} className="cg-btn-ghost text-xs">⚠ Escalate</button>
                      <button onClick={() => resolve(it.id, "approve")} className="cg-btn-danger text-xs">✓ Confirm violation</button>
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </main>
    </div>
  );
}

function Stat({ label, value, accent }: { label: string; value: number | string; accent?: "danger" | "warning" }) {
  const color =
    accent === "danger" ? "text-[color:var(--color-danger)]"
    : accent === "warning" ? "text-[color:var(--color-warning)]"
    : "text-foreground";
  return (
    <div className="cg-card p-4">
      <div className="text-xs text-muted-foreground mb-1">{label}</div>
      <div className={`text-2xl font-bold tabular-nums ${color}`}>{value}</div>
    </div>
  );
}

function Breakdown({ title, data }: { title: string; data: Record<string, number> }) {
  const entries = Object.entries(data ?? {}).sort((a, b) => b[1] - a[1]);
  return (
    <div className="cg-card p-4">
      <h3 className="font-semibold text-sm mb-3">{title}</h3>
      {entries.length === 0 ? (
        <p className="text-sm text-muted-foreground">No data yet.</p>
      ) : (
        <ul className="space-y-1.5 text-sm">
          {entries.map(([k, v]) => (
            <li key={k} className="flex items-center justify-between">
              <span className="text-muted-foreground">{k}</span>
              <span className="font-semibold tabular-nums">{v}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
