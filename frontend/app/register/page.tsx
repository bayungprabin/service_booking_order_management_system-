"use client";

import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell, GuestGate } from "@/components/app-shell";
import { InlineError } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const registerSchema = z.object({
  full_name: z.string().trim().min(1, "Enter your name.").max(255),
  email: z.email("Enter a valid email address."),
  password: z
    .string()
    .min(8, "Use at least 8 characters.")
    .max(128, "Password must be 128 characters or fewer."),
});

type RegisterValues = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const { register: createAccount } = useAuth();
  const [requestError, setRequestError] = useState<string | null>(null);
  const [created, setCreated] = useState(false);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });

  const onSubmit = async (values: RegisterValues) => {
    setRequestError(null);
    setCreated(false);
    try {
      await createAccount(values);
      setCreated(true);
    } catch (cause) {
      setRequestError(
        cause instanceof ApiError
          ? cause.message
          : "We couldn’t create your account. Check your connection and try again.",
      );
    }
  };

  return (
    <GuestGate>
      <AppShell>
        <div className="auth-wrap">
          <section className="surface auth-panel">
            <h1>Create your account.</h1>
            <p>Book services and keep every appointment in one place.</p>
            {created ? (
              <div className="notice" role="status">
                Account created. <Link className="text-link" href="/login">Sign in to continue</Link>
              </div>
            ) : null}
            {requestError ? <InlineError>{requestError}</InlineError> : null}
            {!created ? (
              <form className="form-stack" onSubmit={handleSubmit(onSubmit)} noValidate>
                <div className="field-group">
                  <label className="field-label" htmlFor="full_name">Full name</label>
                  <input
                    autoComplete="name"
                    className="input"
                    id="full_name"
                    aria-invalid={Boolean(errors.full_name)}
                    {...register("full_name")}
                  />
                  {errors.full_name ? <InlineError>{errors.full_name.message}</InlineError> : null}
                </div>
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
                    autoComplete="new-password"
                    className="input"
                    id="password"
                    type="password"
                    aria-invalid={Boolean(errors.password)}
                    {...register("password")}
                  />
                  <span className="field-hint">At least 8 characters.</span>
                  {errors.password ? <InlineError>{errors.password.message}</InlineError> : null}
                </div>
                <button className="button button-dark" disabled={isSubmitting} type="submit">
                  {isSubmitting ? "Creating account…" : "Create account"}
                </button>
              </form>
            ) : null}
            <div className="auth-foot">
              Already registered? <Link href="/login">Sign in</Link>
            </div>
          </section>
        </div>
      </AppShell>
    </GuestGate>
  );
}
