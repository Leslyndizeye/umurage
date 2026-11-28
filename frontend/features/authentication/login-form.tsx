"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { loginSchema, type LoginValues } from "@/lib/schemas";
import { login } from "./auth-api";
import { saveAccessToken } from "./auth-store";

export function LoginForm() {
  const router = useRouter();
  const [error, setError] = useState("");
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
  });

  async function onSubmit(values: LoginValues) {
    setError("");
    try {
      const result = await login(values);
      saveAccessToken(result.access_token);
      router.push("/admin/departments");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Login failed");
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
      <div>
        <label htmlFor="email" className="mb-1 block text-sm font-semibold text-ink">
          Email
        </label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          className="w-full rounded border border-ink/20 bg-white px-3 py-2 outline-none focus:border-blue focus:ring-2 focus:ring-blue/20"
          {...register("email")}
        />
        {errors.email && <p className="mt-1 text-sm text-ink">{errors.email.message}</p>}
      </div>

      <div>
        <label htmlFor="password" className="mb-1 block text-sm font-semibold text-ink">
          Password
        </label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          className="w-full rounded border border-ink/20 bg-white px-3 py-2 outline-none focus:border-blue focus:ring-2 focus:ring-blue/20"
          {...register("password")}
        />
        {errors.password && <p className="mt-1 text-sm text-ink">{errors.password.message}</p>}
      </div>

      {error && (
        <p role="alert" className="rounded border border-ink/20 bg-sand px-3 py-2 text-sm text-ink">
          {error}
        </p>
      )}

      <button
        type="submit"
        disabled={isSubmitting}
        className="w-full rounded bg-blue px-4 py-2 font-semibold text-white disabled:cursor-not-allowed disabled:opacity-60"
      >
        {isSubmitting ? "Signing in..." : "Sign in"}
      </button>
    </form>
  );
}
