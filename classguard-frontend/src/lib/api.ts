import axios, { AxiosError } from "axios";

export const API_BASE = "http://localhost:8000";

export const api = axios.create({ baseURL: API_BASE, timeout: 8000 });

api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("cg_token");
    if (token) {
      config.headers = config.headers ?? {};
      (config.headers as Record<string, string>).Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

export type AuthUser = { id?: string; name?: string; email?: string };

export function getStoredUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem("cg_user");
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("cg_token");
}

export function clearAuth() {
  localStorage.removeItem("cg_token");
  localStorage.removeItem("cg_user");
}

export function isNetworkError(err: unknown): boolean {
  const e = err as AxiosError;
  return !!e?.isAxiosError && (!e.response || e.code === "ECONNABORTED" || e.code === "ERR_NETWORK");
}

/* ---------- DEMO FALLBACK (works without backend) ---------- */

const CONTROVERSY_RULES: Array<{ pattern: RegExp; severity: "HIGH" | "MEDIUM" | "LOW"; reason: string }> = [
  { pattern: /\b(stupid|idiot|dumb|useless|worthless)\b/i, severity: "HIGH", reason: "Demeaning language directed at students." },
  { pattern: /\b(hate|kill|violence|attack)\b/i, severity: "HIGH", reason: "Violent or hateful language detected." },
  { pattern: /\b(religion|caste|hindu|muslim|christian|jew)\b/i, severity: "MEDIUM", reason: "Sensitive religious/communal topic — review context." },
  { pattern: /\b(politic|election|government|modi|bjp|congress)\b/i, severity: "MEDIUM", reason: "Political content in classroom setting." },
  { pattern: /\b(gender|race|caste|discriminat)\b/i, severity: "MEDIUM", reason: "Potentially sensitive social topic." },
  { pattern: /\b(shut up|nonsense|rubbish)\b/i, severity: "LOW", reason: "Dismissive language toward students." },
];

export function localAnalyze(sentence: string): {
  flagged: boolean;
  severity: "HIGH" | "MEDIUM" | "LOW";
  reason: string;
} {
  for (const r of CONTROVERSY_RULES) {
    if (r.pattern.test(sentence)) {
      return { flagged: true, severity: r.severity, reason: r.reason };
    }
  }
  return { flagged: false, severity: "LOW", reason: "" };
}
