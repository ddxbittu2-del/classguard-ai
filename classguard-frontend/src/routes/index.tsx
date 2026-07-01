import { createFileRoute, Link } from "@tanstack/react-router";

export const Route = createFileRoute("/")({
  ssr: false,
  head: () => ({
    meta: [
      { title: "ClassGuard AI — Real-time classroom monitoring" },
      { name: "description", content: "Detect controversial statements in live classes with real-time AI monitoring." },
      { property: "og:title", content: "ClassGuard AI" },
      { property: "og:description", content: "Real-time classroom monitoring for safer learning environments." },
    ],
  }),
  component: Landing,
});

function Landing() {
  return (
    <div className="min-h-screen">
      {/* Nav */}
      <header className="sticky top-0 z-30 bg-[color:var(--color-surface)]/90 backdrop-blur border-b border-[color:var(--color-border)]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2 font-bold">
            <span className="text-xl">🛡️</span> ClassGuard AI
          </Link>
          <nav className="flex items-center gap-2 sm:gap-3 text-sm">
            <a href="#features" className="hidden sm:inline text-muted-foreground hover:text-foreground px-2">Features</a>
            <a href="#how" className="hidden sm:inline text-muted-foreground hover:text-foreground px-2">How it works</a>
            <Link to="/login" className="cg-btn-ghost">Login</Link>
            <Link to="/register" className="cg-btn">Get Started</Link>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 -z-10 opacity-30"
          style={{
            background:
              "radial-gradient(circle at 20% 10%, color-mix(in oklch, var(--color-primary) 35%, transparent), transparent 50%), radial-gradient(circle at 80% 30%, color-mix(in oklch, var(--color-danger) 25%, transparent), transparent 50%)",
          }}
        />
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-20 sm:py-28 text-center">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-[color:var(--color-border)] bg-[color:var(--color-card)]/60 text-xs mb-6">
            <span className="w-2 h-2 rounded-full bg-[color:var(--color-danger)] animate-pulse-dot" />
            Real-time AI-powered classroom monitoring
          </div>
          <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight leading-[1.05] max-w-4xl mx-auto">
            Safer classrooms with{" "}
            <span className="bg-clip-text text-transparent" style={{ backgroundImage: "linear-gradient(90deg, var(--color-primary), var(--color-danger))" }}>
              real-time AI oversight
            </span>
          </h1>
          <p className="mt-5 text-base sm:text-lg text-muted-foreground max-w-2xl mx-auto">
            ClassGuard AI listens to live lectures and instantly detects controversial,
            harmful, or inappropriate statements so administrators can act before issues escalate.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link to="/register" className="cg-btn">Start free trial →</Link>
            <Link to="/login" className="cg-btn-ghost">I already have an account</Link>
          </div>

          {/* Mock dashboard preview */}
          <div className="mt-14 cg-card max-w-4xl mx-auto p-4 text-left shadow-2xl">
            <div className="flex items-center gap-1.5 mb-3">
              <div className="w-3 h-3 rounded-full bg-[color:var(--color-danger)]/70" />
              <div className="w-3 h-3 rounded-full bg-[color:var(--color-warning)]/70" />
              <div className="w-3 h-3 rounded-full bg-[color:var(--color-success)]/70" />
              <span className="ml-3 text-xs text-muted-foreground">dashboard.classguard.ai</span>
            </div>
            <div className="grid grid-cols-4 gap-3 mb-3">
              {[
                { l: "Flags", v: "3", c: "text-[color:var(--color-danger)]" },
                { l: "Analyzed", v: "147", c: "text-[color:var(--color-primary)]" },
                { l: "Time", v: "12:48", c: "text-[color:var(--color-warning)]" },
                { l: "Clear", v: "144", c: "text-[color:var(--color-success)]" },
              ].map((s) => (
                <div key={s.l} className="bg-[color:var(--color-surface)] border border-[color:var(--color-border)] rounded-md p-3">
                  <div className="text-[10px] uppercase text-muted-foreground">{s.l}</div>
                  <div className={`text-xl font-bold ${s.c}`}>{s.v}</div>
                </div>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="bg-[color:var(--color-surface)] border border-[color:var(--color-border)] rounded-md p-3 text-xs space-y-1.5">
                <div className="text-muted-foreground mb-1">Live transcript</div>
                <div className="p-1.5 rounded bg-[color:var(--color-card)]">Today we'll cover quadratic equations…</div>
                <div className="p-1.5 rounded border-l-4 border-[color:var(--color-danger)] bg-[color:var(--color-danger)]/10">Stop being so stupid about this topic.</div>
                <div className="p-1.5 rounded bg-[color:var(--color-card)]">Let's look at the discriminant formula…</div>
              </div>
              <div className="bg-[color:var(--color-surface)] border border-[color:var(--color-border)] rounded-md p-3 text-xs">
                <div className="text-muted-foreground mb-1">🚨 Controversy alert</div>
                <div className="rounded-md border-l-4 border-[color:var(--color-danger)] bg-[color:var(--color-card)] p-2 animate-slide-in">
                  <div className="flex justify-between mb-1">
                    <span className="font-bold text-[color:var(--color-danger)]">HIGH</span>
                    <span className="font-mono text-muted-foreground">10:42:18</span>
                  </div>
                  <div className="italic">"Stop being so stupid about this topic."</div>
                  <div className="text-muted-foreground mt-1">Demeaning language directed at students.</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="max-w-7xl mx-auto px-4 sm:px-6 py-20">
        <div className="text-center mb-12">
          <h2 className="text-3xl sm:text-4xl font-bold">Built for proactive oversight</h2>
          <p className="text-muted-foreground mt-3 max-w-2xl mx-auto">Everything you need to keep classrooms safe and accountable.</p>
        </div>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[
            { icon: "🎙️", t: "Live transcription", d: "Captures every spoken sentence in real time using browser speech recognition." },
            { icon: "🤖", t: "AI controversy detection", d: "Each sentence is scored for harmful, biased, or inappropriate content." },
            { icon: "🚨", t: "Instant alerts", d: "Color-coded severity badges with timestamped reasons appear the moment something is flagged." },
            { icon: "📊", t: "Session history", d: "Browse past sessions with full transcripts and exportable PDF reports." },
            { icon: "🌍", t: "Multi-language", d: "Supports English (IN/US/UK) and Hindi out of the box." },
            { icon: "🔒", t: "Secure by default", d: "JWT-protected, your audio never leaves your device — only text is analyzed." },
          ].map((f) => (
            <div key={f.t} className="cg-card p-6">
              <div className="text-3xl mb-3">{f.icon}</div>
              <h3 className="font-semibold mb-1.5">{f.t}</h3>
              <p className="text-sm text-muted-foreground">{f.d}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How */}
      <section id="how" className="bg-[color:var(--color-surface)] border-y border-[color:var(--color-border)]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-20">
          <div className="text-center mb-12">
            <h2 className="text-3xl sm:text-4xl font-bold">How it works</h2>
          </div>
          <div className="grid gap-6 md:grid-cols-3">
            {[
              { n: "1", t: "Start a session", d: "Name your class and pick a language. Click Start Monitoring." },
              { n: "2", t: "Speak normally", d: "ClassGuard transcribes every sentence and sends it to the AI in real time." },
              { n: "3", t: "Review alerts", d: "Flagged statements appear instantly with severity, reason, and timestamp." },
            ].map((s) => (
              <div key={s.n} className="cg-card p-6">
                <div className="w-10 h-10 rounded-full bg-[color:var(--color-primary)]/15 text-[color:var(--color-primary)] font-bold flex items-center justify-center mb-4">{s.n}</div>
                <h3 className="font-semibold mb-1.5">{s.t}</h3>
                <p className="text-sm text-muted-foreground">{s.d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="max-w-4xl mx-auto px-4 sm:px-6 py-20 text-center">
        <h2 className="text-3xl sm:text-4xl font-bold">Ready to keep your classrooms safe?</h2>
        <p className="text-muted-foreground mt-3">Get started in under a minute — no install required.</p>
        <div className="mt-7 flex flex-wrap justify-center gap-3">
          <Link to="/register" className="cg-btn">Create free account</Link>
          <Link to="/dashboard" className="cg-btn-ghost">Try the dashboard</Link>
        </div>
      </section>

      <footer className="border-t border-[color:var(--color-border)] py-8 text-center text-sm text-muted-foreground">
        © {new Date().getFullYear()} ClassGuard AI. All rights reserved.
      </footer>
    </div>
  );
}
