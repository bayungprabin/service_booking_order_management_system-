"use client";

import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import { ApiError, api } from "@/lib/api";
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
  logout: () => void;
  retry: () => void;
}

const TOKEN_KEY = "service-booking-token";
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
  const token = window.sessionStorage.getItem(TOKEN_KEY);
  if (!token) {
    publish({ user: null, status: "anonymous", error: null });
    return;
  }

  publish({ user: null, status: "loading", error: null });
  try {
    const user = await api.currentUser();
    if (version === requestVersion) {
      publish({ user, status: "authenticated", error: null });
    }
  } catch (cause) {
    if (version !== requestVersion) return;
    if (cause instanceof ApiError && cause.status === 401) {
      window.sessionStorage.removeItem(TOKEN_KEY);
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
  window.sessionStorage.setItem(TOKEN_KEY, token);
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
        window.sessionStorage.removeItem(TOKEN_KEY);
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

function logout() {
  requestVersion += 1;
  window.sessionStorage.removeItem(TOKEN_KEY);
  publish({ user: null, status: "anonymous", error: null });
}

export function AuthProvider({ children }: { children: ReactNode }) {
  useEffect(() => {
    void verifySession();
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
