"use client";

import { useState } from "react";
import Link from "next/link";
import { PublicNavbar } from "@/components/ui/PublicNavbar";
import { apiFetch } from "@/lib/api";

export default function ResetPasswordPage() {
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      const res = await apiFetch<{ message: string }>("/api/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      setStatusMsg(res.message);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Reset failed.");
    }
  };

  return (
    <div className="flex min-h-screen flex-col">
      <PublicNavbar />
      <main id="main-content" tabIndex={-1} className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="glass-card w-full max-w-md p-7 space-y-5">
          <div>
            <h1 className="text-2xl font-extrabold">Reset Password</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">
              Paste your verified reset token and choose a new password (8+ characters).
            </p>
          </div>
          {statusMsg && (
            <div role="status" className="rounded-xl bg-[#10B981]/15 p-3 text-sm text-[#047857] dark:text-[#6EE7B7]">
              {statusMsg}
            </div>
          )}
          {errorMsg && (
            <div role="alert" className="rounded-xl bg-[#EF4444]/15 p-3 text-sm text-[#B91C1C] dark:text-[#FCA5A5]">
              {errorMsg}
            </div>
          )}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="rp-token" className="mb-1 block text-sm font-semibold">
                Reset Token
              </label>
              <input
                id="rp-token"
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                className="scip-input"
              />
            </div>
            <div>
              <label htmlFor="rp-pw" className="mb-1 block text-sm font-semibold">
                New Password
              </label>
              <input
                id="rp-pw"
                type="password"
                autoComplete="new-password"
                minLength={8}
                required
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="scip-input"
              />
            </div>
            <button
              type="submit"
              className="min-h-11 w-full rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-5 py-2.5 text-sm font-bold text-white"
            >
              Update Password
            </button>
          </form>
          <div className="text-center text-xs font-semibold text-[#6D28D9] dark:text-[#C4B5FD]">
            <Link href="/login">Return to Portal Sign In</Link>
          </div>
        </div>
      </main>
    </div>
  );
}
