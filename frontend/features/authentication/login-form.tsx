"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";

import { ApiRequestError } from "@/lib/api";
import { loginSchema, type LoginValues } from "@/lib/schemas";
import { login } from "./auth-api";
import { saveAccessToken } from "./auth-store";

export function LoginForm() {
  const router = useRouter();
  const [toast, setToast] = useState<{ message: string; kind: "status" | "error" } | null>(null);
  const [showPassword, setShowPassword] = useState(false);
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
    if (reason === "logged-out") setToast({ message: "You have been signed out.", kind: "status" });
    else if (reason === "session-expired") setToast({ message: "Your session has expired. Please sign in again.", kind: "status" });
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timeout = window.setTimeout(() => setToast(null), 4500);
    return () => window.clearTimeout(timeout);
  }, [toast]);

  useEffect(() => {
    const message = [errors.email?.message, errors.password?.message].filter(Boolean).join(" ");
    if (message) setToast({ message, kind: "error" });
  }, [errors.email?.message, errors.password?.message]);

  async function onSubmit(values: LoginValues) {
    if (submitStarted.current) return;
    submitStarted.current = true;
    setToast(null);
    try {
      const result = await login(values);
      saveAccessToken(result.access_token);
      setRedirecting(true);
      router.replace("/dashboard");
    } catch (cause: unknown) {
      if (cause instanceof ApiRequestError && cause.status === 401) {
        setToast({ message: "Email or password is incorrect. Check your details and try again.", kind: "error" });
      } else {
        setToast({ message: "Sign-in is temporarily unavailable. Check your connection and try again shortly.", kind: "error" });
      }
    } finally {
      submitStarted.current = false;
    }
  }

  function onInvalidSubmit(formErrors: typeof errors) {
    const message = [formErrors.email?.message, formErrors.password?.message].filter(Boolean).join(" ");
    if (message) setToast({ message, kind: "error" });
  }

  return (
    <form onSubmit={handleSubmit(onSubmit, onInvalidSubmit)} className="space-y-4 lg:relative lg:left-1/2 lg:w-[calc(100%+2.5rem)] lg:-translate-x-1/2">
      <div>
        <div className="mb-1 flex min-h-5 items-center justify-between gap-2">
          <label htmlFor="email" className="block text-[13px] font-semibold text-ink">Email</label>
          {errors.email && <span id="email-error" className="sr-only">{errors.email.message}</span>}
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
          {errors.password && <span id="password-error" className="sr-only">{errors.password.message}</span>}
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
      {toast && <p role={toast.kind === "error" ? "alert" : "status"} aria-live={toast.kind === "error" ? "assertive" : "polite"} className={`fixed right-4 top-4 z-[100] w-[min(380px,calc(100vw-2rem))] rounded-lg border px-4 py-3 text-sm shadow-lg ${toast.kind === "error" ? "border-[#edd3cf] bg-[#fcf3f1] text-[#813a34]" : "border-[#e6e1d8] bg-[#faf8f3] text-[#3d4447]"}`}>{toast.message}</p>}
    </form>
  );
}
