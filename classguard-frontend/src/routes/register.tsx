import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useState, type FormEvent } from "react";
import { api, isNetworkError } from "@/lib/api";

export const Route = createFileRoute("/register")({
  ssr: false,
  head: () => ({ meta: [{ title: "Register — ClassGuard AI" }] }),
  component: RegisterPage,
});

function RegisterPage() {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await api.post("/auth/register", { name, email, password });
      navigate({ to: "/login" });
    } catch (err: unknown) {
      if (isNetworkError(err)) {
        navigate({ to: "/login" });
        return;
      }
      const msg =
        (err as { response?: { data?: { message?: string; detail?: string } } })?.response?.data?.message ??
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        (err as { message?: string })?.message ??
        "Registration failed";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-4">
      <div className="cg-card w-full max-w-md p-8">
        <Link to="/" className="flex items-center gap-2 mb-6">
          <span className="text-2xl">🛡️</span>
          <h1 className="text-xl font-bold">ClassGuard AI</h1>
        </Link>
        <h2 className="text-2xl font-semibold mb-1">Create account</h2>
        <p className="text-sm text-muted-foreground mb-6">Start monitoring your classes.</p>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label className="block text-sm mb-1.5 font-medium">Name</label>
            <input required value={name} onChange={(e) => setName(e.target.value)} className="cg-input" placeholder="Jane Doe" />
          </div>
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
          <button type="submit" disabled={loading} className="cg-btn w-full">{loading ? "Creating…" : "Create Account"}</button>
        </form>
        <p className="text-sm text-muted-foreground text-center mt-6">
          Already have an account?{" "}
          <Link to="/login" className="text-[color:var(--color-primary)] hover:underline">Login</Link>
        </p>
      </div>
    </div>
  );
}
