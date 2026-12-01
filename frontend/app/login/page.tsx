"use client";

import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell, GuestGate } from "@/components/app-shell";
import { InlineError } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const loginSchema = z.object({
  email: z.email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
});

type LoginValues = z.infer<typeof loginSchema>;

function getDestination(role: "CUSTOMER" | "ADMIN"): string {
  if (role === "ADMIN") return "/admin";
  const returnTo = new URLSearchParams(window.location.search).get("returnTo");
  return returnTo && /^\/services\/\d+\/book$/.test(returnTo)
    ? returnTo
    : "/dashboard";
}

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [requestError, setRequestError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });

  const onSubmit = async (values: LoginValues) => {
    setRequestError(null);
    try {
      const user = await login(values.email, values.password);
      router.replace(getDestination(user.role));
    } catch (cause) {
      setRequestError(
        cause instanceof ApiError
          ? cause.message
          : "We couldn’t sign you in. Check your connection and try again.",
      );
    }
  };

  return (
    <GuestGate>
      <AppShell>
        <div className="auth-wrap">
          <section className="surface auth-panel">
            <h1>Welcome back.</h1>
            <p>Sign in to manage bookings or find your next service.</p>
            {requestError ? <InlineError>{requestError}</InlineError> : null}
            <form className="form-stack" onSubmit={handleSubmit(onSubmit)} noValidate>
              <div className="field-group">
                <label className="field-label" htmlFor="email">Email address</label>
                <input
                  autoComplete="email"
                  className="input"
                  id="email"
                  type="email"
                  aria-invalid={Boolean(errors.email)}
                  {...register("email")}
                />
                {errors.email ? <InlineError>{errors.email.message}</InlineError> : null}
              </div>
              <div className="field-group">
                <label className="field-label" htmlFor="password">Password</label>
                <input
                  autoComplete="current-password"
                  className="input"
                  id="password"
                  type="password"
                  aria-invalid={Boolean(errors.password)}
                  {...register("password")}
                />
                {errors.password ? <InlineError>{errors.password.message}</InlineError> : null}
              </div>
              <button className="button button-dark" disabled={isSubmitting} type="submit">
                {isSubmitting ? "Signing in…" : "Sign in"}
              </button>
            </form>
            <div className="auth-foot">
              New here? <Link href="/register">Create a customer account</Link>
            </div>
          </section>
        </div>
      </AppShell>
    </GuestGate>
  );
}
