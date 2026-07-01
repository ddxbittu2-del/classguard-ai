import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useEffect, useRef, useState, useCallback } from "react";
import { api, getToken, isNetworkError, localAnalyze } from "@/lib/api";
import { AppHeader } from "@/components/AppHeader";
import { PermissionOverlay } from "@/components/PermissionOverlay";

export const Route = createFileRoute("/dashboard")({
  ssr: false,
  head: () => ({ meta: [{ title: "Dashboard — ClassGuard AI" }] }),
  component: DashboardPage,
});

type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
type TranscriptLine = { id: string; ts: string; text: string; flagged: boolean; pending?: boolean };
type Alert = { id: string; ts: string; sentence: string; reason: string; severity: Severity };

type StoredSession = {
  id: string;
  name: string;
  language: string;
  created_at: string;
  duration: string;
  duration_sec: number;
  sentence_count: number;
  flag_count: number;
  clear_count: number;
  transcript: TranscriptLine[];
  alerts: Alert[];
};

const sevColor: Record<Severity, { bg: string; text: string; border: string }> = {
  CRITICAL: { bg: "bg-[color:var(--color-danger)]/25", text: "text-[color:var(--color-danger)]", border: "border-[color:var(--color-danger)]" },
  HIGH: { bg: "bg-[color:var(--color-danger)]/15", text: "text-[color:var(--color-danger)]", border: "border-[color:var(--color-danger)]" },
  MEDIUM: { bg: "bg-[color:var(--color-warning)]/15", text: "text-[color:var(--color-warning)]", border: "border-[color:var(--color-warning)]" },
  LOW: { bg: "bg-[color:var(--color-success)]/15", text: "text-[color:var(--color-success)]", border: "border-[color:var(--color-success)]" },
};

function nowStamp() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}
function fmtElapsed(sec: number) {
  const m = Math.floor(sec / 60).toString().padStart(2, "0");
  const s = (sec % 60).toString().padStart(2, "0");
  return `${m}:${s}`;
}

function persistSession(s: StoredSession) {
  const key = "cg_sessions";
  const raw = localStorage.getItem(key);
  const list: StoredSession[] = raw ? JSON.parse(raw) : [];
  const existing = list.findIndex((x) => x.id === s.id);
  if (existing >= 0) list[existing] = s;
  else list.unshift(s);
  localStorage.setItem(key, JSON.stringify(list.slice(0, 50)));
}

function DashboardPage() {
  const navigate = useNavigate();
  const [authReady, setAuthReady] = useState(false);
  useEffect(() => {
    if (!getToken()) navigate({ to: "/login" });
    else setAuthReady(true);
  }, [navigate]);

  const [sessionName, setSessionName] = useState("Math Class - Grade 10");
  const [language, setLanguage] = useState("en-IN");
  const [monitoring, setMonitoring] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);

  const [transcript, setTranscript] = useState<TranscriptLine[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [elapsed, setElapsed] = useState(0);
  const [permBlocked, setPermBlocked] = useState(false);
  const [flashing, setFlashing] = useState(false);
  const [pendingCount, setPendingCount] = useState(0);
  const [demoMode, setDemoMode] = useState(false);
  // Live, not-yet-finalized words coming from speech recognition.
  const [interim, setInterim] = useState("");
  // "mic" = this device's microphone, "tab" = audio captured from another tab.
  const [captureMode, setCaptureMode] = useState<"mic" | "tab" | null>(null);

  const recognitionRef = useRef<unknown>(null);
  const monitoringRef = useRef(false);
  const transcriptBoxRef = useRef<HTMLDivElement>(null);
  const sessionIdRef = useRef<string | null>(null);
  const sessionMetaRef = useRef<{ name: string; language: string; created_at: string } | null>(null);
  const transcriptRef = useRef<TranscriptLine[]>([]);
  const alertsRef = useRef<Alert[]>([]);
  const elapsedRef = useRef(0);
  // Tab-audio capture refs.
  const captureRef = useRef(false);
  const displayStreamRef = useRef<MediaStream | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);

  // Length of each audio chunk sent to the backend for transcription (ms).
  const CHUNK_MS = 7000;

  useEffect(() => { transcriptRef.current = transcript; }, [transcript]);
  useEffect(() => { alertsRef.current = alerts; }, [alerts]);
  useEffect(() => { elapsedRef.current = elapsed; }, [elapsed]);

  const flagCount = transcript.filter((t) => t.flagged).length;
  const clearCount = transcript.filter((t) => !t.flagged && !t.pending).length;

  useEffect(() => {
    if (!monitoring) return;
    const t = setInterval(() => setElapsed((e) => e + 1), 1000);
    return () => clearInterval(t);
  }, [monitoring]);

  useEffect(() => {
    if (transcriptBoxRef.current) transcriptBoxRef.current.scrollTop = transcriptBoxRef.current.scrollHeight;
  }, [transcript, interim]);

  const analyzeSentence = useCallback(async (text: string) => {
    const tempId = crypto.randomUUID();
    setTranscript((prev) => [...prev, { id: tempId, ts: nowStamp(), text, flagged: false, pending: true }]);
    setPendingCount((c) => c + 1);

    let flagged = false;
    let severity: Severity = "MEDIUM";
    let reason = "Flagged by ClassGuard AI";

    try {
      const { data } = await api.post("/analyze", { sentence: text, session_id: sessionIdRef.current });
      flagged = !!data?.flagged;
      severity = (data?.severity?.toUpperCase?.() as Severity) || "MEDIUM";
      reason = data?.reason ?? reason;
    } catch (err) {
      if (isNetworkError(err)) {
        const local = localAnalyze(text);
        flagged = local.flagged;
        severity = local.severity;
        reason = local.reason;
        setDemoMode(true);
      }
    }

    setTranscript((prev) => prev.map((l) => (l.id === tempId ? { ...l, flagged, pending: false } : l)));
    if (flagged) {
      setAlerts((prev) => [{ id: crypto.randomUUID(), ts: nowStamp(), sentence: text, reason, severity }, ...prev]);
      setFlashing(true);
      setTimeout(() => setFlashing(false), 600);
    }
    setPendingCount((c) => Math.max(0, c - 1));
  }, []);

  const startRecognition = useCallback(() => {
    const w = window as unknown as { webkitSpeechRecognition?: new () => unknown; SpeechRecognition?: new () => unknown };
    const Ctor = w.webkitSpeechRecognition ?? w.SpeechRecognition;
    if (!Ctor) {
      alert("Speech Recognition not supported. Please use Chrome.");
      return;
    }
    const rec = new Ctor() as {
      continuous: boolean; interimResults: boolean; lang: string;
      onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }>; resultIndex: number }) => void;
      onerror: (e: { error: string }) => void;
      onend: () => void;
      start: () => void;
      stop: () => void;
    };
    rec.continuous = true;
    // interimResults = true streams partial words live (every word as it's
    // heard, e.g. from a playing video) instead of only complete sentences.
    rec.interimResults = true;
    rec.lang = language;
    rec.onresult = (e) => {
      let interimText = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const result = e.results[i];
        const text = result[0].transcript;
        if (result.isFinal) {
          // Sentence finalized -> commit it as a permanent line + analyze.
          const finalText = text.trim();
          if (finalText) analyzeSentence(finalText);
        } else {
          // Still being recognized -> show the words live.
          interimText += text;
        }
      }
      setInterim(interimText.trim());
    };
    rec.onerror = (e) => {
      if (e.error === "not-allowed" || e.error === "service-not-allowed") {
        setPermBlocked(true);
        monitoringRef.current = false;
        setMonitoring(false);
      }
    };
    rec.onend = () => {
      if (monitoringRef.current) {
        try { rec.start(); } catch { /* noop */ }
      }
    };
    try { rec.start(); recognitionRef.current = rec; } catch { /* noop */ }
  }, [language, analyzeSentence]);

  // Shared: create a backend session (falls back to a local id if offline) and
  // reset the live UI state. Returns the session id.
  async function beginSession(): Promise<string> {
    let sid: string | null = null;
    try {
      const { data } = await api.post("/sessions/start", { name: sessionName, language });
      sid = data?.session_id ?? data?.id ?? null;
    } catch (err) {
      if (isNetworkError(err)) setDemoMode(true);
    }
    if (!sid) sid = "local-" + crypto.randomUUID();

    sessionIdRef.current = sid;
    sessionMetaRef.current = { name: sessionName, language, created_at: new Date().toISOString() };
    setSessionId(sid);
    setTranscript([]);
    setAlerts([]);
    setInterim("");
    setElapsed(0);
    monitoringRef.current = true;
    setMonitoring(true);
    return sid;
  }

  // Send one recorded audio chunk to the backend for Gemini transcription + analysis.
  async function sendAudioChunk(blob: Blob) {
    setPendingCount((c) => c + 1);
    setInterim("🎧 Transcribing audio…");
    try {
      const form = new FormData();
      form.append("session_id", sessionIdRef.current ?? "");
      form.append("audio", blob, "chunk.webm");
      const { data } = await api.post("/analyze/audio", form, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 60000,
      });
      const text: string = (data?.transcript ?? "").trim();
      if (text) {
        const flagged = !!data?.flagged;
        const severity = (data?.severity?.toUpperCase?.() as Severity) || "MEDIUM";
        const reason = data?.reason ?? "Flagged by ClassGuard AI";
        setTranscript((prev) => [...prev, { id: crypto.randomUUID(), ts: nowStamp(), text, flagged }]);
        if (flagged) {
          setAlerts((prev) => [{ id: crypto.randomUUID(), ts: nowStamp(), sentence: text, reason, severity }, ...prev]);
          setFlashing(true);
          setTimeout(() => setFlashing(false), 600);
        }
      }
    } catch (err) {
      if (isNetworkError(err)) setDemoMode(true);
    } finally {
      setInterim("");
      setPendingCount((c) => Math.max(0, c - 1));
    }
  }

  // Record captured tab audio in self-contained ~CHUNK_MS webm clips, looping
  // until capture stops. A fresh MediaRecorder per clip keeps each blob decodable.
  function recordChunk() {
    const stream = displayStreamRef.current;
    if (!stream || !captureRef.current) return;
    const audioOnly = new MediaStream(stream.getAudioTracks());
    let mr: MediaRecorder;
    try {
      mr = new MediaRecorder(audioOnly, { mimeType: "audio/webm;codecs=opus" });
    } catch {
      mr = new MediaRecorder(audioOnly);
    }
    mediaRecorderRef.current = mr;
    const parts: Blob[] = [];
    mr.ondataavailable = (e) => { if (e.data && e.data.size > 0) parts.push(e.data); };
    mr.onstop = () => {
      const blob = new Blob(parts, { type: mr.mimeType || "audio/webm" });
      if (blob.size > 1200) sendAudioChunk(blob); // ignore near-silent tiny clips
      if (captureRef.current) recordChunk();        // record the next clip
    };
    mr.start();
    setTimeout(() => { try { if (mr.state !== "inactive") mr.stop(); } catch { /* noop */ } }, CHUNK_MS);
  }

  // Capture audio from ANOTHER browser tab (e.g. a teacher's video) and monitor it.
  async function startTabCapture() {
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
    } catch {
      return; // user cancelled the picker
    }
    if (stream.getAudioTracks().length === 0) {
      stream.getTracks().forEach((t) => t.stop());
      alert('No tab audio captured. In the picker, choose the "Chrome Tab" with the video and tick "Also share tab audio".');
      return;
    }
    // We only need the audio; drop the video track to save resources.
    stream.getVideoTracks().forEach((t) => t.stop());
    displayStreamRef.current = stream;
    // If the user stops sharing via Chrome's bar, end monitoring cleanly.
    stream.getAudioTracks()[0].addEventListener("ended", () => stopMonitoring());

    setCaptureMode("tab");
    await beginSession();
    captureRef.current = true;
    recordChunk();
  }

  async function startMonitoring() {
    try {
      await navigator.mediaDevices.getUserMedia({ audio: true });
      setPermBlocked(false);
    } catch {
      setPermBlocked(true);
      return;
    }
    setCaptureMode("mic");
    await beginSession();
    startRecognition();
  }

  async function stopMonitoring() {
    monitoringRef.current = false;
    setMonitoring(false);
    setInterim("");
    setCaptureMode(null);

    // Stop mic speech recognition (mic mode).
    const rec = recognitionRef.current as { stop?: () => void } | null;
    try { rec?.stop?.(); } catch { /* noop */ }

    // Stop tab-audio capture (tab mode): the recorder's onstop sends the final clip.
    captureRef.current = false;
    try {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      }
    } catch { /* noop */ }
    displayStreamRef.current?.getTracks().forEach((t) => t.stop());
    displayStreamRef.current = null;

    // Save session locally so /sessions can list it
    const sid = sessionIdRef.current;
    const meta = sessionMetaRef.current;
    if (sid && meta) {
      const dur = elapsedRef.current;
      const stored: StoredSession = {
        id: sid,
        name: meta.name,
        language: meta.language,
        created_at: meta.created_at,
        duration: fmtElapsed(dur),
        duration_sec: dur,
        sentence_count: transcriptRef.current.length,
        flag_count: alertsRef.current.length,
        clear_count: Math.max(0, transcriptRef.current.length - alertsRef.current.length),
        transcript: transcriptRef.current,
        alerts: alertsRef.current,
      };
      persistSession(stored);
    }

    try {
      await api.post("/sessions/end", { session_id: sessionIdRef.current });
    } catch { /* noop */ }
  }

  function retryPermission() {
    navigator.mediaDevices.getUserMedia({ audio: true })
      .then(() => setPermBlocked(false))
      .catch(() => setPermBlocked(true));
  }

  if (!authReady) return null;

  return (
    <div className={`min-h-screen ${flashing ? "animate-flash-red" : ""}`}>
      <AppHeader live={monitoring} />
      {permBlocked && <PermissionOverlay onRetry={retryPermission} />}

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        {demoMode && (
          <div className="cg-card p-3 border-[color:var(--color-warning)]/40 bg-[color:var(--color-warning)]/10 text-sm">
            <strong className="text-[color:var(--color-warning)]">Demo mode:</strong>
            <span className="text-muted-foreground ml-1">
              Backend at <code>localhost:8000</code> is offline. Using local keyword-based controversy detection so you can preview the UI.
            </span>
          </div>
        )}

        <section className="cg-card p-5">
          <div className="grid gap-4 md:grid-cols-[1fr_180px_auto] items-end">
            <div>
              <label className="block text-sm mb-1.5 font-medium">Session name</label>
              <input value={sessionName} onChange={(e) => setSessionName(e.target.value)} className="cg-input" disabled={monitoring} />
            </div>
            <div>
              <label className="block text-sm mb-1.5 font-medium">Language</label>
              <select value={language} onChange={(e) => setLanguage(e.target.value)} className="cg-input" disabled={monitoring}>
                <option value="en-IN">English (India)</option>
                <option value="hi-IN">Hindi (India)</option>
                <option value="en-US">English (US)</option>
                <option value="en-GB">English (UK)</option>
              </select>
            </div>
            <div>
              {monitoring ? (
                <button onClick={stopMonitoring} className="cg-btn-danger w-full md:w-auto">⏹ Stop Monitoring</button>
              ) : (
                <div className="flex flex-col sm:flex-row gap-2">
                  <button onClick={startTabCapture} className="cg-btn w-full md:w-auto" title="Capture audio from another browser tab (e.g. a teacher's video) and analyze it via Gemini">
                    🎬 Capture Tab Audio
                  </button>
                  <button onClick={startMonitoring} className="cg-btn-ghost w-full md:w-auto" title="Use this device's microphone">
                    🎙 Mic
                  </button>
                </div>
              )}
            </div>
          </div>
          {!monitoring && (
            <p className="text-xs text-muted-foreground mt-3">
              <strong>Capture Tab Audio:</strong> open the teacher's video in another Chrome tab, click the button, pick that
              <strong> Chrome Tab</strong> and tick <strong>“Also share tab audio”</strong>. Gemini transcribes it (Hindi/English) and emails you on abusive content.
            </p>
          )}
          {sessionId && (
            <p className="text-xs text-muted-foreground mt-3">
              Session ID: <code>{sessionId}</code>
              {captureMode === "tab" && <span className="ml-2 text-[color:var(--color-primary)]">● Capturing tab audio</span>}
              {captureMode === "mic" && <span className="ml-2 text-[color:var(--color-primary)]">● Listening on microphone</span>}
            </p>
          )}
        </section>

        <section className="grid gap-4 grid-cols-2 lg:grid-cols-4">
          <StatCard icon="🚨" label="Flags Detected" value={flagCount} accent="danger" />
          <StatCard icon="📄" label="Sentences Analyzed" value={transcript.length} accent="primary" />
          <StatCard icon="⏱️" label="Monitor Time" value={fmtElapsed(elapsed)} accent="warning" />
          <StatCard icon="✅" label="Clear Statements" value={clearCount} accent="success" />
        </section>

        <section className="grid gap-6 lg:grid-cols-2">
          <div className="cg-card p-5 flex flex-col">
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-semibold flex items-center gap-2">
                📝 Live Transcript
                {pendingCount > 0 && (
                  <span className="inline-block w-3 h-3 border-2 border-[color:var(--color-primary)] border-t-transparent rounded-full animate-spin" />
                )}
              </h2>
              <button onClick={() => setTranscript([])} className="cg-btn-ghost text-xs">Clear</button>
            </div>
            <div
              ref={transcriptBoxRef}
              className="bg-[color:var(--color-surface)] border border-[color:var(--color-border)] rounded-lg p-3 overflow-y-auto"
              style={{ height: 300 }}
            >
              {transcript.length === 0 && !interim ? (
                <div className="h-full flex flex-col items-center justify-center text-muted-foreground text-sm">
                  <div className="text-3xl mb-2">🎙️</div>
                  Waiting for spoken sentences…
                </div>
              ) : (
                <ul className="space-y-2">
                  {transcript.map((l) => (
                    <li
                      key={l.id}
                      className={`text-sm rounded-md px-3 py-2 border-l-4 ${
                        l.flagged
                          ? "bg-[color:var(--color-danger)]/10 border-[color:var(--color-danger)]"
                          : "bg-[color:var(--color-card)] border-transparent"
                      }`}
                    >
                      <span className="text-muted-foreground text-xs mr-2 font-mono">{l.ts}</span>
                      <span className={l.pending ? "opacity-60 italic" : ""}>{l.text}</span>
                    </li>
                  ))}
                  {interim && (
                    <li className="text-sm rounded-md px-3 py-2 border-l-4 bg-[color:var(--color-card)] border-[color:var(--color-primary)]">
                      <span className="text-muted-foreground text-xs mr-2 font-mono">{nowStamp()}</span>
                      <span className="opacity-70 italic">{interim}</span>
                    </li>
                  )}
                </ul>
              )}
            </div>
          </div>

          <div className="cg-card p-5 flex flex-col">
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-semibold">🚨 Controversy Alerts</h2>
              <button onClick={() => setAlerts([])} className="cg-btn-ghost text-xs">Clear Alerts</button>
            </div>
            <div className="overflow-y-auto pr-1" style={{ maxHeight: 500 }}>
              {alerts.length === 0 ? (
                <div className="h-[300px] flex flex-col items-center justify-center text-muted-foreground text-sm border border-dashed border-[color:var(--color-border)] rounded-lg">
                  <div className="text-4xl mb-2">🔍</div>
                  No alerts yet. You're all clear.
                </div>
              ) : (
                <ul className="space-y-3">
                  {alerts.map((a) => {
                    const c = sevColor[a.severity] ?? sevColor.MEDIUM;
                    return (
                      <li
                        key={a.id}
                        className={`animate-slide-in rounded-lg p-3 border-l-4 ${c.border} bg-[color:var(--color-surface)] border border-[color:var(--color-border)]`}
                      >
                        <div className="flex items-center justify-between gap-2 mb-2">
                          <span className={`text-xs font-bold px-2 py-0.5 rounded ${c.bg} ${c.text}`}>{a.severity}</span>
                          <span className="text-xs text-muted-foreground font-mono">{a.ts}</span>
                        </div>
                        <p className="italic text-sm mb-1">"{a.sentence}"</p>
                        <p className="text-xs text-muted-foreground">{a.reason}</p>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}

function StatCard({ icon, label, value, accent }: { icon: string; label: string; value: number | string; accent: "danger" | "primary" | "warning" | "success" }) {
  const map = {
    danger: "text-[color:var(--color-danger)]",
    primary: "text-[color:var(--color-primary)]",
    warning: "text-[color:var(--color-warning)]",
    success: "text-[color:var(--color-success)]",
  };
  return (
    <div className="cg-card p-4">
      <div className="text-xs text-muted-foreground flex items-center gap-1.5 mb-2">
        <span>{icon}</span>{label}
      </div>
      <div className={`text-3xl font-bold tabular-nums ${map[accent]}`}>{value}</div>
    </div>
  );
}
