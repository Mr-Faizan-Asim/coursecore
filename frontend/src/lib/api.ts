import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

/**
 * Axios client for the CourseCore API.
 *
 * - Attaches the JWT access token to every request.
 * - On a 401 it refreshes the access token once (concurrent requests share the
 *   same refresh) and replays the request; if refreshing fails the session ends.
 */

const ACCESS_KEY = "coursecore.access";
const REFRESH_KEY = "coursecore.refresh";

export const API_BASE = import.meta.env.VITE_API_URL ?? "/api";

function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string | null) {
  try {
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    /* storage unavailable (private mode) — tokens live for this page only */
  }
}

let memoryAccess: string | null = read(ACCESS_KEY);
let memoryRefresh: string | null = read(REFRESH_KEY);
let onSessionExpired: (() => void) | null = null;

export const tokens = {
  get access() {
    return memoryAccess;
  },
  get refresh() {
    return memoryRefresh;
  },
  set(access: string, refresh?: string) {
    memoryAccess = access;
    write(ACCESS_KEY, access);
    if (refresh) {
      memoryRefresh = refresh;
      write(REFRESH_KEY, refresh);
    }
  },
  clear() {
    memoryAccess = null;
    memoryRefresh = null;
    write(ACCESS_KEY, null);
    write(REFRESH_KEY, null);
  },
};

export function setSessionExpiredHandler(handler: (() => void) | null) {
  onSessionExpired = handler;
}

export const api = axios.create({ baseURL: API_BASE, timeout: 60_000 });

api.interceptors.request.use((config) => {
  if (memoryAccess) config.headers.Authorization = `Bearer ${memoryAccess}`;
  return config;
});

let refreshing: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  if (!memoryRefresh) throw new Error("No refresh token");
  const { data } = await axios.post(`${API_BASE}/auth/token/refresh/`, { refresh: memoryRefresh });
  tokens.set(data.access, data.refresh);
  return data.access as string;
}

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean };

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as RetriableConfig | undefined;
    const isAuthCall = original?.url?.includes("/auth/token");
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall && memoryRefresh) {
      original._retried = true;
      try {
        refreshing ??= refreshAccessToken().finally(() => {
          refreshing = null;
        });
        const access = await refreshing;
        original.headers.Authorization = `Bearer ${access}`;
        return api(original);
      } catch {
        tokens.clear();
        onSessionExpired?.();
      }
    }
    return Promise.reject(error);
  },
);

interface ErrorEnvelope {
  error?: { message?: string; fields?: Record<string, string[] | string> };
}

/** Human-readable message from any API error. */
export function errorMessage(error: unknown, fallback = "Something went wrong. Try again."): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as ErrorEnvelope | undefined;
    if (data?.error?.message) return data.error.message;
    if (error.code === "ECONNABORTED") return "The server took too long to respond. Try again.";
    if (!error.response) return "Can't reach the server. Check your connection.";
  }
  if (error instanceof Error && error.message) return error.message;
  return fallback;
}

/** Field-level validation errors keyed by field name. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!axios.isAxiosError(error)) return {};
  const fields = (error.response?.data as ErrorEnvelope | undefined)?.error?.fields ?? {};
  return Object.fromEntries(
    Object.entries(fields).map(([key, value]) => [key, Array.isArray(value) ? String(value[0]) : String(value)]),
  );
}
