"use client";

import type { ReactNode } from "react";
import { Toaster } from "sonner";
import { AuthProvider } from "@/lib/auth";

export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <AuthProvider>
      {children}
      <Toaster
        closeButton
        duration={6000}
        position="top-right"
        richColors
        theme="light"
        toastOptions={{ style: { borderRadius: 0, fontFamily: "var(--font-body)" } }}
      />
    </AuthProvider>
  );
}
