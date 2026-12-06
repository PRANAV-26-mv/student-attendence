"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Eye, EyeOff, Lock, ShieldAlert } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";

interface PortalLoginFormProps {
  portal: "admin" | "faculty" | "student";
  title: string;
  subtitle: string;
  accentGradient: string;
  redirectPath: string;
}

export function PortalLoginForm({
  portal,
  title,
  subtitle,
  accentGradient,
  redirectPath,
}: PortalLoginFormProps) {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [needs2FA, setNeeds2FA] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await apiFetch(`/api/auth/login/${portal}`, {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          totp_code: needs2FA ? totpCode : undefined,
        }),
      });
      router.push(redirectPath);
    } catch (err) {
      if (err instanceof ApiError && err.message === "2FA_REQUIRED") {
        setNeeds2FA(true);
        setError("Enter your 6-digit Two-Factor Authentication code to complete sign-in.");
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Unable to sign in. Please check your credentials.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main id="main-content" tabIndex={-1} className="flex flex-1 items-center justify-center px-4 py-12">
      <div className="glass-card w-full max-w-md p-7 sm:p-8">
        <Link
          href="/login"
          className="mb-5 inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--text-muted)] hover:text-[#6D28D9]"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          All Login Portals
        </Link>

        <div className="mb-6 flex items-center gap-3">
          <div
            className={`flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br ${accentGradient} text-white shadow-md`}
          >
            <Lock className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-xl font-extrabold tracking-tight">{title}</h1>
            <p className="text-xs text-[var(--text-muted)]">{subtitle}</p>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="mb-5 flex items-start gap-2 rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-3 text-sm text-[#B91C1C] dark:text-[#FCA5A5]"
          >
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor={`${portal}-email`} className="mb-1.5 block text-sm font-semibold">
              Institutional Email <span aria-hidden="true">*</span>
            </label>
            <input
              id={`${portal}-email`}
              name="email"
              type="email"
              autoComplete="username"
              spellCheck={false}
              required
              enterKeyHint="next"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={`${portal}@scip.campus.edu`}
              className="scip-input"
            />
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label htmlFor={`${portal}-password`} className="block text-sm font-semibold">
                Password <span aria-hidden="true">*</span>
              </label>
              <Link
                href="/forgot-password"
                className="text-xs font-semibold text-[#6D28D9] hover:underline dark:text-[#C4B5FD]"
              >
                Forgot password?
              </Link>
            </div>
            <div className="relative">
              <input
                id={`${portal}-password`}
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                required
                enterKeyHint={needs2FA ? "next" : "done"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="scip-input pr-12"
              />
              <button
                type="button"
                aria-pressed={showPassword}
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((v) => !v)}
                className="absolute inset-y-0 right-1 flex w-11 items-center justify-center rounded-xl text-[var(--text-muted)] hover:text-[var(--text-main)]"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Eye className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            </div>
          </div>

          {needs2FA && (
            <div>
              <label htmlFor="totp-code" className="mb-1.5 block text-sm font-semibold">
                Authenticator 2FA Code
              </label>
              <input
                id="totp-code"
                name="totp_code"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="\d{6}"
                required
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value)}
                placeholder="6-digit code"
                className="scip-input"
              />
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className={`mt-2 flex min-h-12 w-full items-center justify-center rounded-xl bg-gradient-to-r ${accentGradient} px-5 py-3 text-sm font-bold text-white shadow-lg transition hover:opacity-95 disabled:opacity-60`}
          >
            {submitting ? "Verifying..." : `Sign In to ${portal.charAt(0).toUpperCase() + portal.slice(1)} Portal`}
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-[var(--text-muted)]">
          Protected by Argon2id hashing, HTTP-only session cookies, CSRF verification & RBAC.
        </p>
      </div>
    </main>
  );
}
