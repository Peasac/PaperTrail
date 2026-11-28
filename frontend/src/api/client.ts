/**
 * The only place that talks HTTP. Owner: P1.
 * Pages never call fetch: they use the hooks in src/api/<module>.ts, which use apiFetch.
 */
import type { components } from "./schema";

export type Schemas = components["schemas"];
export type User = Schemas["User"];

export const API_BASE: string = import.meta.env.VITE_API_URL ?? "/api";

const SESSION_KEY = "pt.session";

export interface Session {
  token: string;
  user: User;
}

/** localStorage can be missing or throw (private mode); never crash on it. */
export function loadSession(): Session | null {
  try {
    const raw = window.localStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
}

export function saveSession(session: Session | null): void {
  try {
    if (session) window.localStorage.setItem(SESSION_KEY, JSON.stringify(session));
    else window.localStorage.removeItem(SESSION_KEY);
  } catch {
    /* ignore */
  }
}

/** Error with the FastAPI `detail`, including `{rule, message}` for 409 rule violations. */
export class ApiError extends Error {
  status: number;
  detail: unknown;
  rule?: string;

  constructor(status: number, detail: unknown) {
    const message =
      typeof detail === "string"
        ? detail
        : detail && typeof detail === "object" && "message" in detail
          ? String((detail as { message: unknown }).message)
          : `Request failed (${status})`;
    super(message);
    this.status = status;
    this.detail = detail;
    if (detail && typeof detail === "object" && "rule" in detail) {
      this.rule = String((detail as { rule: unknown }).rule);
    }
  }
}

type Query = Record<string, string | number | boolean | null | undefined>;

export interface ApiOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  query?: Query;
  json?: unknown;
  form?: FormData;
  signal?: AbortSignal;
}

export async function apiFetch<T>(path: string, opts: ApiOptions = {}): Promise<T> {
  const url = new URL(API_BASE + path, window.location.origin);
  for (const [k, v] of Object.entries(opts.query ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  const headers: Record<string, string> = { Accept: "application/json" };
  const session = loadSession();
  if (session) headers.Authorization = `Bearer ${session.token}`;
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.json);
  }

  const res = await fetch(url, {
    method: opts.method ?? (body ? "POST" : "GET"),
    headers,
    body,
    signal: opts.signal,
  });

  if (res.status === 401 && session) {
    saveSession(null);
    window.dispatchEvent(new Event("pt:logout"));
  }
  if (!res.ok) {
    let detail: unknown = res.statusText;
    try {
      detail = ((await res.json()) as { detail?: unknown }).detail ?? detail;
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail);
  }
  const type = res.headers.get("content-type") ?? "";
  if (type.includes("application/json")) return (await res.json()) as T;
  return (await res.blob()) as T;
}
