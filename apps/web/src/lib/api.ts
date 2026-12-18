"use client";

export interface AuthSession {
  access_token: string;
  user: {
    user_id: string;
    email: string;
    full_name: string;
    organization_id: string;
    role: "worker" | "reviewer" | "supervisor" | "org_admin" | "eval_engineer" | "platform_admin";
    preferred_language: "bn" | "hi" | "or" | "en";
  };
}

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

const SESSION_KEY = "karma_auth_session_v1";

export function getSavedSession(): AuthSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as AuthSession) : null;
  } catch {
    return null;
  }
}

export function saveSession(session: AuthSession | null): void {
  if (typeof window === "undefined") return;
  if (!session) {
    localStorage.removeItem(SESSION_KEY);
  } else {
    localStorage.setItem(SESSION_KEY, JSON.stringify(session));
  }
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const session = getSavedSession();
  const headers = new Headers(init.headers || {});
  if (session?.access_token) {
    headers.set("Authorization", `Bearer ${session.access_token}`);
  }
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let msg = `API error (${res.status})`;
    try {
      const body = await res.json();
      msg = body?.detail?.error?.message || body?.detail || msg;
    } catch {
      // keep default message
    }
    throw new Error(msg);
  }
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

export async function loginDemoRole(email: string): Promise<AuthSession> {
  const data = await apiFetch<AuthSession>("/auth/demo-session", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
  saveSession(data);
  return data;
}
