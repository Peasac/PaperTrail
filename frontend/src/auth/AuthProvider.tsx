/** Session state: who is logged in, login and logout. Owner: P1. */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { loadSession, saveSession, type Session, type User } from "@/api/client";
import { useLogin, type Role } from "@/api/platform";

interface AuthValue {
  user: User | null;
  login: (role: Role, userCode?: string, password?: string) => Promise<User>;
  logout: () => void;
  loggingIn: boolean;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => loadSession());
  const qc = useQueryClient();
  const loginMutation = useLogin();

  const logout = useCallback(() => {
    saveSession(null);
    setSession(null);
    qc.clear();
  }, [qc]);

  // apiFetch fires this when the token is rejected (expired or invalid)
  useEffect(() => {
    const onLogout = () => setSession(null);
    window.addEventListener("pt:logout", onLogout);
    return () => window.removeEventListener("pt:logout", onLogout);
  }, []);

  const login = useCallback(
    async (role: Role, userCode?: string, password?: string) => {
      const out = await loginMutation.mutateAsync({
        role,
        user_code: userCode || null,
        password: password || null,
      });
      const next = { token: out.access_token, user: out.user };
      saveSession(next);
      qc.clear();
      setSession(next);
      return out.user;
    },
    [loginMutation, qc],
  );

  const value = useMemo<AuthValue>(
    () => ({ user: session?.user ?? null, login, logout, loggingIn: loginMutation.isPending }),
    [session, login, logout, loginMutation.isPending],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
