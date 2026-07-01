import { Link, useNavigate } from "@tanstack/react-router";
import { clearAuth, getStoredUser } from "@/lib/api";

export function AppHeader({ live = false }: { live?: boolean }) {
  const navigate = useNavigate();
  const user = getStoredUser();

  function logout() {
    clearAuth();
    navigate({ to: "/login" });
  }

  return (
    <header className="sticky top-0 z-30 bg-[color:var(--color-surface)]/95 backdrop-blur border-b border-[color:var(--color-border)]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <Link to="/dashboard" className="flex items-center gap-2 min-w-0">
          <span className="text-xl">🛡️</span>
          <span className="font-bold truncate">ClassGuard AI</span>
          {live && (
            <span className="ml-3 hidden sm:inline-flex items-center gap-1.5 text-xs font-bold text-[color:var(--color-danger)] bg-[color:var(--color-danger)]/10 border border-[color:var(--color-danger)]/30 px-2 py-0.5 rounded-full">
              <span className="w-2 h-2 rounded-full bg-[color:var(--color-danger)] animate-pulse-dot" />
              LIVE
            </span>
          )}
        </Link>
        <nav className="flex items-center gap-2 sm:gap-4 text-sm">
          <Link to="/dashboard" className="text-muted-foreground hover:text-foreground hidden sm:inline">Dashboard</Link>
          <Link to="/review" className="text-muted-foreground hover:text-foreground">Review Queue</Link>
          <Link to="/sessions" className="text-muted-foreground hover:text-foreground">Sessions</Link>
          <span className="hidden md:inline text-muted-foreground">|</span>
          <span className="hidden md:inline text-sm truncate max-w-[180px]">
            {user?.name ?? user?.email ?? "Account"}
          </span>
          <button onClick={logout} className="cg-btn-ghost">Logout</button>
        </nav>
      </div>
    </header>
  );
}
