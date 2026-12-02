"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { ArrowRight, LogOut } from "lucide-react";
import { useAuth } from "@/lib/auth";
import type { UserRole } from "@/lib/types";
import { ErrorState, LoadingState } from "@/components/ui";

interface NavItem {
  href: string;
  label: string;
}

function getNavigation(role: UserRole | null): NavItem[] {
  if (role === "ADMIN") {
    return [
      { href: "/admin", label: "Overview" },
      { href: "/admin/services", label: "Services" },
      { href: "/admin/bookings", label: "Bookings" },
    ];
  }
  if (role === "CUSTOMER") {
    return [
      { href: "/dashboard", label: "Overview" },
      { href: "/services", label: "Services" },
      { href: "/bookings", label: "My bookings" },
    ];
  }
  return [{ href: "/services", label: "Services" }];
}

export function AppShell({
  children,
  wide = false,
}: {
  children: ReactNode;
  wide?: boolean;
}) {
  const { user, logout, status, error } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const navigation = getNavigation(user?.role ?? null);

  return (
    <div className="app-frame">
      <header className="topbar">
        <Link className="wordmark" href={user?.role === "ADMIN" ? "/admin" : "/services"}>
          <span className="wordmark-mark" aria-hidden="true">S</span>
          <span>Service booking</span>
        </Link>
        <nav className="main-nav" aria-label="Main navigation">
          {navigation.map((item) => {
            const active =
              pathname === item.href ||
              (item.href !== "/admin" && pathname.startsWith(`${item.href}/`));
            return (
              <Link
                aria-current={active ? "page" : undefined}
                className={`nav-link${active ? " is-active" : ""}`}
                href={item.href}
                key={item.href}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="topbar-user">
          {user ? (
            <>
              <span className="user-name">{user.full_name}</span>
              <button
                className="icon-button signout-button"
                onClick={() => {
                  void logout().then(() => router.replace("/services"));
                }}
                type="button"
              >
                <LogOut aria-hidden="true" size={17} />
                <span>Sign out</span>
              </button>
            </>
          ) : status === "anonymous" ? (
            <>
              <Link className="topbar-text-link" href="/login">Sign in</Link>
              <Link className="topbar-cta" href="/register">
                Create account <ArrowRight aria-hidden="true" size={15} />
              </Link>
            </>
          ) : status === "error" ? (
            <span role="alert">{error ?? "Your session could not be checked."}</span>
          ) : null}
        </div>
      </header>
      <main className={`main-content${wide ? " main-content-wide" : ""}`}>
        {children}
      </main>
      <footer className="site-footer">
        <span>Service booking</span>
        <span>Find a service. Book a time.</span>
      </footer>
    </div>
  );
}

export function RoleGate({
  role,
  children,
}: {
  role: UserRole;
  children: ReactNode;
}) {
  const { user, status, error, retry } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "anonymous") {
      router.replace("/login");
      return;
    }
    if (status === "authenticated" && user && user.role !== role) {
      router.replace(user.role === "ADMIN" ? "/admin" : "/dashboard");
    }
  }, [role, router, status, user]);

  if (status === "error") {
    return (
      <AppShell>
        <ErrorState message={error ?? "Your session could not be checked."} onRetry={retry} />
      </AppShell>
    );
  }
  if (status !== "authenticated" || !user || user.role !== role) {
    return (
      <AppShell>
        <LoadingState label="Checking your access" />
      </AppShell>
    );
  }

  return <>{children}</>;
}

export function GuestGate({ children }: { children: ReactNode }) {
  const { user, status, error, retry } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (status === "authenticated" && user) {
      router.replace(user.role === "ADMIN" ? "/admin" : "/dashboard");
    }
  }, [router, status, user]);

  if (status === "error") {
    return (
      <AppShell>
        <ErrorState
          message={error ?? "Your session could not be checked."}
          onRetry={retry}
        />
      </AppShell>
    );
  }

  if (status === "loading" || status === "authenticated") {
    return (
      <AppShell>
        <LoadingState
          label={
            status === "loading"
              ? "Checking your session"
              : "Redirecting to your account"
          }
        />
      </AppShell>
    );
  }

  return <>{children}</>;
}
