"use client";

import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import {
  AUTH_SESSION_EXPIRED_EVENT,
  ApiError,
  api,
  clearAccessToken,
  getAccessToken,
  refreshAccessToken,
  setAccessToken,
} from "@/lib/api";
import type { User } from "@/lib/types";

type AuthStatus = "loading" | "authenticated" | "anonymous" | "error";

interface AuthSnapshot {
  user: User | null;
  status: AuthStatus;
  error: string | null;
}

interface AuthActions {
  login: (email: string, password: string) => Promise<User>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
  }) => Promise<User>;
  logout: () => Promise<void>;
  retry: () => void;
}

const initialSnapshot: AuthSnapshot = {
  user: null,
  status: "loading",
  error: null,
};

let snapshot = initialSnapshot;
let requestVersion = 0;
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function getSnapshot() {
  return snapshot;
}

function getServerSnapshot() {
  return initialSnapshot;
}

function publish(next: AuthSnapshot) {
  snapshot = next;
  listeners.forEach((listener) => listener());
}

async function verifySession() {
  const version = ++requestVersion;
  publish({ user: null, status: "loading", error: null });
  try {
    if (!getAccessToken()) {
      const token = await refreshAccessToken();
      if (!token) {
        if (version === requestVersion) {
          publish({ user: null, status: "anonymous", error: null });
        }
        return;
      }
    }

    const user = await api.currentUser();
    if (version === requestVersion) {
      publish({ user, status: "authenticated", error: null });
    }
  } catch (cause) {
    if (version !== requestVersion) return;
    if (cause instanceof ApiError && cause.status === 401) {
      clearAccessToken();
      publish({ user: null, status: "anonymous", error: null });
      return;
    }
    publish({
      user: null,
      status: "error",
      error:
        cause instanceof Error
          ? cause.message
          : "Your session could not be checked. Try again.",
    });
  }
}

async function login(email: string, password: string): Promise<User> {
  const { access_token: token } = await api.login({ email, password });
  setAccessToken(token);
  const version = ++requestVersion;
  publish({ user: null, status: "loading", error: null });
  try {
    const user = await api.currentUser();
    if (version === requestVersion) {
      publish({ user, status: "authenticated", error: null });
    }
    return user;
  } catch (cause) {
    if (version === requestVersion) {
      if (cause instanceof ApiError && cause.status === 401) {
        clearAccessToken();
        publish({ user: null, status: "anonymous", error: null });
      } else {
        publish({
          user: null,
          status: "error",
          error:
            cause instanceof Error
              ? cause.message
              : "Your account was verified, but your session could not be loaded.",
        });
      }
    }
    throw cause;
  }
}

async function logout(): Promise<void> {
  requestVersion += 1;
  clearAccessToken();
  publish({ user: null, status: "anonymous", error: null });
  try {
    await api.logout();
  } catch (cause) {
    publish({
      user: null,
      status: "error",
      error:
        cause instanceof Error
          ? cause.message
          : "You were signed out locally, but the server could not revoke the session.",
    });
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  useEffect(() => {
    const handleSessionExpired = () => {
      requestVersion += 1;
      publish({ user: null, status: "anonymous", error: null });
    };
    window.addEventListener(AUTH_SESSION_EXPIRED_EVENT, handleSessionExpired);
    void verifySession();
    return () => {
      window.removeEventListener(
        AUTH_SESSION_EXPIRED_EVENT,
        handleSessionExpired,
      );
    };
  }, []);

  return children;
}

export function useAuth(): AuthSnapshot & AuthActions {
  const state = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  return {
    ...state,
    login,
    register: api.register,
    logout,
    retry: () => void verifySession(),
  };
}
