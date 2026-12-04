"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";

import { loginSchema, type LoginValues } from "@/lib/schemas";
import { login } from "./auth-api";
import { saveAccessToken } from "./auth-store";

export function LoginForm() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [sessionNotice, setSessionNotice] = useState("");
  const [redirecting, setRedirecting] = useState(false);
  const submitStarted = useRef(false);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    mode: "onBlur",
    reValidateMode: "onChange",
  });

  useEffect(() => {
    const reason = new URLSearchParams(window.location.search).get("reason");
    if (reason === "logged-out") setSessionNotice("You have been signed out.");
    else if (reason === "session-expired") setSessionNotice("Your session has expired. Please sign in again.");
  }, []);

  useEffect(() => {
    if (!error) return;
    const timeout = window.setTimeout(() => setError(""), 5000);
    return () => window.clearTimeout(timeout);
  }, [error]);

  async function onSubmit(values: LoginValues) {
    if (submitStarted.current) return;
    submitStarted.current = true;
    setError("");
    try {
      const result = await login(values);
      saveAccessToken(result.access_token);
      setRedirecting(true);
      router.replace("/dashboard");
    } catch {
      // Keep API and network details out of the public sign-in screen.
      setError("We couldn't sign you in. Check your details or try again shortly.");
    } finally {
      submitStarted.current = false;
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
      {sessionNotice && <p role="status" className="rounded-lg border border-[#e6e1d8] bg-[#faf8f3] px-3 py-2.5 text-sm text-[#3d4447]">{sessionNotice}</p>}
      <div>
        <div className="mb-1 flex min-h-5 items-center justify-between gap-2">
          <label htmlFor="email" className="block text-[13px] font-semibold text-ink">Email</label>
          {errors.email && <span id="email-error" role="alert" className="text-right text-[11px] leading-4 text-[#913f36]">{errors.email.message}</span>}
        </div>
        <input
          id="email"
          type="email"
          autoComplete="email"
          aria-invalid={Boolean(errors.email)}
          aria-describedby={errors.email ? "email-error" : undefined}
          className={`mt-1.5 w-full rounded-md border bg-white px-3 py-2 text-[13px] outline-none transition focus:border-[#246bfd] focus:ring-4 focus:ring-[#246bfd]/10 ${errors.email ? "border-[#a84b40]" : "border-[#dedfd9]"}`}
          {...register("email")}
        />
      </div>

      <div>
        <div className="mb-1 flex min-h-5 items-center justify-between gap-2">
          <label htmlFor="password" className="block text-[13px] font-semibold text-ink">Password</label>
          {errors.password && <span id="password-error" role="alert" className="text-right text-[11px] leading-4 text-[#913f36]">{errors.password.message}</span>}
        </div>
        <div className="relative mt-1.5">
          <input
            id="password"
            type={showPassword ? "text" : "password"}
            autoComplete="current-password"
            aria-invalid={Boolean(errors.password)}
            aria-describedby={errors.password ? "password-error" : undefined}
            className={`w-full rounded-md border bg-white px-3 py-2 pr-16 text-[13px] outline-none transition focus:border-[#246bfd] focus:ring-4 focus:ring-[#246bfd]/10 ${errors.password ? "border-[#a84b40]" : "border-[#dedfd9]"}`}
            {...register("password")}
          />
          <button
            type="button"
            aria-label={showPassword ? "Hide password" : "Show password"}
            aria-pressed={showPassword}
            onClick={() => setShowPassword((visible) => !visible)}
            className="absolute inset-y-0 right-3 text-[10px] font-semibold uppercase tracking-[.08em] text-[#59635d] hover:text-[#1e2428]"
          >
            {showPassword ? "Hide" : "Show"}
          </button>
        </div>
      </div>

      <button
        type="submit"
        disabled={isSubmitting || redirecting}
        className="w-full rounded-full bg-[#1e2428] px-5 py-3 text-[13px] font-semibold text-white transition hover:bg-[#303a3f] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#246bfd] disabled:cursor-not-allowed disabled:opacity-60"
      >
        {redirecting ? "Opening your workspace…" : isSubmitting ? "Signing in…" : "Sign in"}
      </button>
      {error && <p role="alert" aria-live="polite" className="fixed right-4 top-4 z-50 w-[min(380px,calc(100vw-2rem))] rounded-lg border border-[#edd3cf] bg-[#fcf3f1] px-4 py-3 text-sm text-[#813a34] shadow-lg">{error}</p>}
    </form>
  );
}
