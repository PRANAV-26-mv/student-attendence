"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  CheckCircle2,
  GraduationCap,
  Lock,
  ShieldAlert,
  Users,
} from "lucide-react";
import { PublicNavbar } from "@/components/ui/PublicNavbar";
import { apiFetch } from "@/lib/api";

interface DemoAccount {
  role: "admin" | "faculty" | "student";
  label: string;
  email: string;
  password: string;
}

export default function DemoLoginPage() {
  const router = useRouter();
  const [accounts, setAccounts] = useState<DemoAccount[]>([]);
  const [selectedRole, setSelectedRole] = useState<"admin" | "faculty" | "student" | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiFetch<{ enabled: boolean; accounts: DemoAccount[] }>("/api/auth/demo-accounts")
      .then((res) => {
        if (!active) return;
        if (res.enabled && res.accounts.length > 0) {
          setAccounts(res.accounts);
          setSelectedRole(res.accounts[0].role);
        }
      })
      .catch(() => {
        if (active) setError("Unable to load demo accounts from the backend.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const selectedAccount = accounts.find((a) => a.role === selectedRole) || null;

  const handleDemoSignIn = async () => {
    if (!selectedAccount) return;
    setError(null);
    setSubmitting(true);
    try {
      const res = await apiFetch<{
        user: { role: "admin" | "faculty" | "student" };
      }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email: selectedAccount.email,
          password: selectedAccount.password,
        }),
      });
      router.push(`/${res.user.role}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const roleIcon = (role: DemoAccount["role"]) => {
    if (role === "admin") return <Lock className="h-5 w-5" aria-hidden="true" />;
    if (role === "faculty") return <Users className="h-5 w-5" aria-hidden="true" />;
    return <GraduationCap className="h-5 w-5" aria-hidden="true" />;
  };

  return (
    <div className="flex min-h-screen flex-col">
      <PublicNavbar />
      <main id="main-content" tabIndex={-1} className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="glass-card w-full max-w-2xl p-7 sm:p-8 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Link
              href="/login"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--text-muted)] hover:text-[#6D28D9]"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Standard Login
            </Link>
            <span className="rounded-full bg-[var(--bg-lavender)] px-3 py-1 text-xs font-semibold text-[#6D28D9] dark:text-[#C4B5FD]">
              GVN Company &bull; Demo Access
            </span>
          </div>

          <div>
            <h1 className="text-2xl font-extrabold tracking-tight">Demo Account Login</h1>
            <p className="mt-1 text-sm text-[var(--text-muted)]">
              Select one of the three role accounts below to view its login ID &amp; password and sign directly into that portal.
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-3 text-sm text-[#B91C1C] dark:text-[#FCA5A5]"
            >
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {loading ? (
            <p className="text-sm text-[var(--text-muted)]">Loading available demo accounts...</p>
          ) : accounts.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-[var(--border-glass)] p-6 text-center text-sm text-[var(--text-muted)]">
              Demo login is not enabled on this server. Please sign in on the{" "}
              <Link href="/login" className="font-bold text-[#6D28D9] underline">
                standard login page
              </Link>
              .
            </div>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-3" role="radiogroup" aria-label="Select demo account">
                {accounts.map((acc) => {
                  const selected = acc.role === selectedRole;
                  return (
                    <button
                      key={acc.role}
                      type="button"
                      role="radio"
                      aria-checked={selected}
                      onClick={() => setSelectedRole(acc.role)}
                      className={`flex flex-col justify-between rounded-2xl border p-4 text-left transition ${
                        selected
                          ? "border-[#6D28D9] bg-[var(--bg-lavender)] shadow-md ring-2 ring-[#8B5CF6]/40"
                          : "border-[var(--border-glass)] bg-[var(--bg-secondary)]/60 hover:border-[#8B5CF6]"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#312E81] text-white">
                          {roleIcon(acc.role)}
                        </span>
                        {selected && (
                          <CheckCircle2 className="h-5 w-5 text-[#6D28D9] dark:text-[#C4B5FD]" aria-hidden="true" />
                        )}
                      </div>
                      <div className="mt-3">
                        <p className="text-sm font-extrabold capitalize">{acc.role}</p>
                        <p className="text-[11px] text-[var(--text-muted)]">{acc.label}</p>
                      </div>
                      <div className="mt-3 rounded-xl bg-[var(--bg-glass)] p-2.5 text-xs space-y-1 border border-[var(--border-glass)]">
                        <p className="truncate">
                          <span className="font-semibold text-[var(--text-muted)]">ID: </span>
                          <span className="font-mono font-bold">{acc.email}</span>
                        </p>
                        <p className="truncate">
                          <span className="font-semibold text-[var(--text-muted)]">Pass: </span>
                          <span className="font-mono font-bold">{acc.password}</span>
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>

              {selectedAccount && (
                <div className="rounded-2xl bg-[var(--bg-lavender)]/60 p-4 flex flex-wrap items-center justify-between gap-4">
                  <div className="text-xs space-y-0.5">
                    <p className="font-bold text-[#6D28D9] dark:text-[#C4B5FD] uppercase">
                      Selected: {selectedAccount.role}
                    </p>
                    <p>
                      Email: <span className="font-mono font-bold">{selectedAccount.email}</span> &bull; Password:{" "}
                      <span className="font-mono font-bold">{selectedAccount.password}</span>
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={handleDemoSignIn}
                    className="min-h-12 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-6 py-2.5 text-sm font-bold text-white shadow-lg transition hover:opacity-95 disabled:opacity-60"
                  >
                    {submitting ? "Signing In..." : `Login as ${selectedAccount.role.charAt(0).toUpperCase() + selectedAccount.role.slice(1)}`}
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}
