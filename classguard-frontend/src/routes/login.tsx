import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useState, type FormEvent } from "react";
import { api, isNetworkError } from "@/lib/api";

export const Route = createFileRoute("/login")({
  ssr: false,
  head: () => ({ meta: [{ title: "Login — ClassGuard AI" }] }),
  component: LoginPage,
});

function LoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  function persistAndGo(token: string, user: { name?: string; email: string }) {
    localStorage.setItem("cg_token", token);
    localStorage.setItem("cg_user", JSON.stringify(user));
    navigate({ to: "/dashboard" });
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const { data } = await api.post("/auth/login", { email, password });
      const token = data?.token ?? data?.access_token ?? data?.jwt ?? "demo-token";
      const user = data?.user ?? { email };
      persistAndGo(token, user);
    } catch (err: unknown) {
      if (isNetworkError(err)) {
        // Backend offline -> demo mode
        persistAndGo("demo-token-" + Date.now(), { email, name: email.split("@")[0] });
        return;
      }
      const msg =
        (err as { response?: { data?: { message?: string; detail?: string } } })?.response?.data?.message ??
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        (err as { message?: string })?.message ??
        "Login failed";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }

  function demoLogin() {
    persistAndGo("demo-token", { email: "demo@classguard.ai", name: "Demo Teacher" });
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <div className="cg-card w-full max-w-md p-8">
        <Link to="/" className="flex items-center gap-2 mb-6">
          <span className="text-2xl">🛡️</span>
          <h1 className="text-xl font-bold">ClassGuard AI</h1>
        </Link>
        <h2 className="text-2xl font-semibold mb-1">Welcome back</h2>
        <p className="text-sm text-muted-foreground mb-6">Sign in to continue monitoring.</p>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label className="block text-sm mb-1.5 font-medium">Email</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="cg-input" placeholder="you@school.edu" />
          </div>
          <div>
            <label className="block text-sm mb-1.5 font-medium">Password</label>
            <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} className="cg-input" placeholder="••••••••" />
          </div>
          {error && (
            <div className="text-sm text-[color:var(--color-danger)] bg-[color:var(--color-danger)]/10 border border-[color:var(--color-danger)]/30 rounded-md px-3 py-2">{error}</div>
          )}
          <button type="submit" disabled={loading} className="cg-btn w-full">{loading ? "Signing in…" : "Login"}</button>
        </form>
        <button onClick={demoLogin} className="cg-btn-ghost w-full mt-3">Continue with Demo Account</button>
        <p className="text-sm text-muted-foreground text-center mt-6">
          Don't have an account?{" "}
          <Link to="/register" className="text-[color:var(--color-primary)] hover:underline">Register</Link>
        </p>
      </div>
    </div>
  );
}
