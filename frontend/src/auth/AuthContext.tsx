import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api, setSessionExpiredHandler, tokens } from "../lib/api";
import type { Role, User } from "../lib/types";

interface RegisterInput {
  email: string;
  password: string;
  first_name: string;
  last_name: string;
  role: "student" | "instructor";
}

interface AuthState {
  user: User | null;
  status: "loading" | "authenticated" | "anonymous";
  login: (email: string, password: string) => Promise<User>;
  register: (input: RegisterInput) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  hasRole: (...roles: Role[]) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthState["status"]>(tokens.access ? "loading" : "anonymous");

  const endSession = useCallback(() => {
    tokens.clear();
    setUser(null);
    setStatus("anonymous");
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    setSessionExpiredHandler(endSession);
    return () => setSessionExpiredHandler(null);
  }, [endSession]);

  const refreshUser = useCallback(async () => {
    const { data } = await api.get<User>("/auth/me/");
    setUser(data);
    setStatus("authenticated");
  }, []);

  // Restore the session from a stored token on first load.
  useEffect(() => {
    if (!tokens.access) return;
    let cancelled = false;
    api
      .get<User>("/auth/me/")
      .then(({ data }) => {
        if (cancelled) return;
        setUser(data);
        setStatus("authenticated");
      })
      .catch(() => {
        if (!cancelled) endSession();
      });
    return () => {
      cancelled = true;
    };
  }, [endSession]);

  const login = useCallback(async (email: string, password: string) => {
    const { data } = await api.post<{ access: string; refresh: string; user: User }>("/auth/token/", {
      email,
      password,
    });
    tokens.set(data.access, data.refresh);
    setUser(data.user);
    setStatus("authenticated");
    return data.user;
  }, []);

  const register = useCallback(async (input: RegisterInput) => {
    const { data } = await api.post<{ access: string; refresh: string; user: User }>("/auth/register/", input);
    tokens.set(data.access, data.refresh);
    setUser(data.user);
    setStatus("authenticated");
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    const refresh = tokens.refresh;
    if (refresh) {
      await api.post("/auth/logout/", { refresh }).catch(() => undefined);
    }
    endSession();
  }, [endSession]);

  const hasRole = useCallback((...roles: Role[]) => Boolean(user && roles.includes(user.role)), [user]);

  const value = useMemo(
    () => ({ user, status, login, register, logout, refreshUser, hasRole }),
    [user, status, login, register, logout, refreshUser, hasRole],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

/** Convenience for components that only render for a signed-in user. */
// eslint-disable-next-line react-refresh/only-export-components
export function useUser(): User {
  const { user } = useAuth();
  if (!user) throw new Error("useUser called without an authenticated user");
  return user;
}
