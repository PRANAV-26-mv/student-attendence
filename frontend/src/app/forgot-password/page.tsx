"use client";

import { useState } from "react";
import Link from "next/link";
import { PublicNavbar } from "@/components/ui/PublicNavbar";
import { apiFetch } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string }>("/api/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setMessage(res.message);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Request failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col">
      <PublicNavbar />
      <main id="main-content" tabIndex={-1} className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="glass-card w-full max-w-md p-7 space-y-5">
          <div>
            <h1 className="text-2xl font-extrabold">Forgot Password</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">
              Enter your institutional email to receive a password reset token.
            </p>
          </div>
          {message && (
            <div role="status" className="rounded-xl bg-[#10B981]/15 p-3 text-sm text-[#047857] dark:text-[#6EE7B7]">
              {message}
            </div>
          )}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="fp-email" className="mb-1 block text-sm font-semibold">
                Email Address
              </label>
              <input
                id="fp-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="scip-input"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="min-h-11 w-full rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-5 py-2.5 text-sm font-bold text-white"
            >
              {loading ? "Sending..." : "Send Reset Instructions"}
            </button>
          </form>
          <div className="flex justify-between text-xs font-semibold text-[#6D28D9] dark:text-[#C4B5FD]">
            <Link href="/reset-password">Have a reset token?</Link>
            <Link href="/login">Back to Sign In</Link>
          </div>
        </div>
      </main>
    </div>
  );
}
