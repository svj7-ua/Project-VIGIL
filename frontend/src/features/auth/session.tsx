import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { QueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo } from "react";
import type { ReactNode } from "react";

import i18n, { isLocale, setLocale } from "../../i18n";
import { ApiError, api, send, setUnauthorizedHandler } from "../../lib/api";
import type { AuthStatus, User } from "../../lib/types";

const SESSION_KEY = ["session"] as const;
const STATUS_KEY = ["auth-status"] as const;

/**
 * Drops every cached query except the session itself. `qc.clear()` would also remove the
 * session query that `SessionProvider` is observing, and the observer would then never see
 * the value we set next (the UI would stay on the login screen until a reload).
 */
function dropDataCache(qc: QueryClient): void {
  qc.removeQueries({ predicate: (q) => q.queryKey[0] !== SESSION_KEY[0] });
}

export interface SessionValue {
  user: User | null;
  loading: boolean;
  /** The session or the auth mode could not be read (network, server). */
  error: unknown;
  retry: () => void;
  /** False in personal mode: there are no accounts, sign-in or sessions. */
  authRequired: boolean;
  /** True while no account exists yet (first run). */
  setupRequired: boolean;
  login: (username: string, password: string) => Promise<User>;
  setup: (input: { username: string; password: string; displayName?: string }) => Promise<User>;
  logout: () => Promise<void>;
  setUser: (user: User) => void;
}

const SessionContext = createContext<SessionValue | null>(null);

async function fetchMe(): Promise<User | null> {
  try {
    return await api<User>("/auth/me");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const me = useQuery({ queryKey: SESSION_KEY, queryFn: fetchMe, staleTime: Infinity });
  const status = useQuery({
    queryKey: STATUS_KEY,
    queryFn: () => api<AuthStatus>("/auth/status"),
  });

  // A 401 on any authenticated call means the session is gone: show the login screen.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      dropDataCache(qc);
      qc.setQueryData(SESSION_KEY, null);
      void qc.invalidateQueries({ queryKey: STATUS_KEY });
    });
    return () => setUnauthorizedHandler(null);
  }, [qc]);

  const user = me.data ?? null;

  // The language saved in the account wins when signing in.
  const userId = user?.id;
  const userLocale = user?.locale;
  useEffect(() => {
    if (userLocale && isLocale(userLocale) && userLocale !== i18n.language) void setLocale(userLocale);
  }, [userId, userLocale]);

  const setUser = useCallback((next: User) => qc.setQueryData(SESSION_KEY, next), [qc]);

  const login = useCallback(
    async (username: string, password: string) => {
      const next = await send<User>("POST", "/auth/login", { username, password });
      dropDataCache(qc);
      qc.setQueryData(SESSION_KEY, next);
      return next;
    },
    [qc],
  );

  const setup = useCallback(
    async (input: { username: string; password: string; displayName?: string }) => {
      const next = await send<User>("POST", "/auth/setup", {
        username: input.username,
        password: input.password,
        display_name: input.displayName || null,
        locale: isLocale(i18n.language) ? i18n.language : "es-ES",
      });
      dropDataCache(qc);
      qc.setQueryData(SESSION_KEY, next);
      return next;
    },
    [qc],
  );

  const logout = useCallback(async () => {
    try {
      await send("POST", "/auth/logout");
    } finally {
      dropDataCache(qc); // nothing cached may leak to the next user
      qc.setQueryData(SESSION_KEY, null);
    }
  }, [qc]);

  const value = useMemo<SessionValue>(
    () => ({
      user,
      loading: me.isPending || status.isPending,
      error: me.error ?? status.error,
      retry: () => {
        void me.refetch();
        void status.refetch();
      },
      // Unknown counts as "accounts on": the safe side for the sign-out and password controls.
      authRequired: status.data?.auth_required ?? true,
      setupRequired: status.data?.setup_required ?? false,
      login,
      setup,
      logout,
      setUser,
    }),
    [user, me, status, login, setup, logout, setUser],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession must be used inside <SessionProvider>");
  return value;
}

/** Like `useSession` but returns null outside a provider (e.g. in isolated component tests). */
export function useOptionalSession(): SessionValue | null {
  return useContext(SessionContext);
}
