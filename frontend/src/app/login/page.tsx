"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CheckCircle2, Cpu, Eye, EyeOff, Lock, ShieldAlert } from "lucide-react";
import { PublicNavbar } from "@/components/ui/PublicNavbar";
import { apiFetch, ApiError } from "@/lib/api";

export default function UnifiedLoginPage() {
  const router = useRouter();
  const [initialized, setInitialized] = useState<boolean>(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [needs2FA, setNeeds2FA] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // First-run setup form (shown ONLY when 0 users exist in database)
  const [setupForm, setSetupForm] = useState({
    admin_email: "",
    admin_password: "",
    faculty_email: "",
    faculty_password: "",
    student_email: "",
    student_password: "",
    seed_campus_blocks: true,
  });

  useEffect(() => {
    let active = true;
    apiFetch<{ initialized: boolean }>("/api/auth/bootstrap-status")
      .then((res) => {
        if (active) setInitialized(res.initialized);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfoMsg(null);
    setSubmitting(true);
    try {
      const res = await apiFetch<{
        user: { role: "admin" | "faculty" | "student" };
      }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          totp_code: needs2FA ? totpCode : undefined,
        }),
      });
      router.push(`/${res.user.role}`);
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

  const handleInitialSetup = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await apiFetch("/api/auth/setup-initial", {
        method: "POST",
        body: JSON.stringify({
          admin_email: setupForm.admin_email,
          admin_password: setupForm.admin_password,
          seed_campus_blocks: setupForm.seed_campus_blocks,
          faculty_email: setupForm.faculty_email || undefined,
          faculty_password: setupForm.faculty_password || undefined,
          student_email: setupForm.student_email || undefined,
          student_password: setupForm.student_password || undefined,
        }),
      });
      setInitialized(true);
      setEmail(setupForm.admin_email);
      setInfoMsg("Campus initialized with Sunflower, Mechanical, AS, IB blocks & Digital Library. You may now sign in.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Initialization failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col">
      <PublicNavbar />
      <main id="main-content" tabIndex={-1} className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="glass-card w-full max-w-md p-7 sm:p-8">
          <div className="mb-4 inline-flex items-center gap-1.5 rounded-full bg-[var(--bg-lavender)] px-3 py-1 text-xs font-semibold text-[#6D28D9] dark:text-[#C4B5FD]">
            <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Unified Campus Sign In &bull; GVN Company</span>
          </div>

          <div className="mb-6 flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-[#8B5CF6] to-[#312E81] text-white shadow-md">
              <Lock className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-xl font-extrabold tracking-tight">
                {initialized ? "Sign In to SCIP" : "First-Run Campus Setup"}
              </h1>
              <p className="text-xs text-[var(--text-muted)]">
                {initialized
                  ? "Admin, Faculty & Student accounts route automatically by verified role."
                  : "This fresh database has no accounts yet. Provision your Admin & Campus blocks to begin."}
              </p>
            </div>
          </div>

          {infoMsg && (
            <div
              role="status"
              className="mb-5 flex items-start gap-2 rounded-xl border border-[#10B981]/40 bg-[#10B981]/10 p-3 text-sm text-[#047857] dark:text-[#6EE7B7]"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{infoMsg}</span>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="mb-5 flex items-start gap-2 rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-3 text-sm text-[#B91C1C] dark:text-[#FCA5A5]"
            >
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {!initialized ? (
            <form onSubmit={handleInitialSetup} className="space-y-3">
              <div>
                <label htmlFor="init-adm-email" className="mb-1 block text-xs font-semibold">
                  Admin Email *
                </label>
                <input
                  id="init-adm-email"
                  type="email"
                  required
                  value={setupForm.admin_email}
                  onChange={(e) => setSetupForm({ ...setupForm, admin_email: e.target.value })}
                  placeholder="admin@gmail.com"
                  className="scip-input"
                />
              </div>
              <div>
                <label htmlFor="init-adm-pw" className="mb-1 block text-xs font-semibold">
                  Admin Password (4+ chars) *
                </label>
                <input
                  id="init-adm-pw"
                  type="password"
                  minLength={4}
                  required
                  value={setupForm.admin_password}
                  onChange={(e) => setSetupForm({ ...setupForm, admin_password: e.target.value })}
                  className="scip-input"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label htmlFor="init-fac-email" className="mb-1 block text-xs font-semibold">
                    Faculty Email
                  </label>
                  <input
                    id="init-fac-email"
                    type="email"
                    value={setupForm.faculty_email}
                    onChange={(e) => setSetupForm({ ...setupForm, faculty_email: e.target.value })}
                    placeholder="faculty@gmail.com"
                    className="scip-input"
                  />
                </div>
                <div>
                  <label htmlFor="init-fac-pw" className="mb-1 block text-xs font-semibold">
                    Faculty Password
                  </label>
                  <input
                    id="init-fac-pw"
                    type="password"
                    minLength={4}
                    value={setupForm.faculty_password}
                    onChange={(e) => setSetupForm({ ...setupForm, faculty_password: e.target.value })}
                    className="scip-input"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label htmlFor="init-stu-email" className="mb-1 block text-xs font-semibold">
                    Student Email
                  </label>
                  <input
                    id="init-stu-email"
                    type="email"
                    value={setupForm.student_email}
                    onChange={(e) => setSetupForm({ ...setupForm, student_email: e.target.value })}
                    placeholder="student@gmail.com"
                    className="scip-input"
                  />
                </div>
                <div>
                  <label htmlFor="init-stu-pw" className="mb-1 block text-xs font-semibold">
                    Student Password
                  </label>
                  <input
                    id="init-stu-pw"
                    type="password"
                    minLength={4}
                    value={setupForm.student_password}
                    onChange={(e) => setSetupForm({ ...setupForm, student_password: e.target.value })}
                    className="scip-input"
                  />
                </div>
              </div>
              <label className="flex items-center gap-2 pt-1 text-xs font-semibold">
                <input
                  type="checkbox"
                  checked={setupForm.seed_campus_blocks}
                  onChange={(e) => setSetupForm({ ...setupForm, seed_campus_blocks: e.target.checked })}
                  className="h-4 w-4"
                />
                Load Sunflower, Mechanical, AS, IB blocks &amp; Digital Library sample data
              </label>
              <button
                type="submit"
                disabled={submitting}
                className="mt-2 flex min-h-12 w-full items-center justify-center rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-5 py-3 text-sm font-bold text-white shadow-lg"
              >
                {submitting ? "Initializing..." : "Initialize Campus Platform"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label htmlFor="unified-email" className="mb-1.5 block text-sm font-semibold">
                  Institutional Email <span aria-hidden="true">*</span>
                </label>
                <input
                  id="unified-email"
                  name="email"
                  type="email"
                  autoComplete="username"
                  spellCheck={false}
                  required
                  enterKeyHint="next"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@scip.campus.edu"
                  className="scip-input"
                />
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label htmlFor="unified-password" className="block text-sm font-semibold">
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
                    id="unified-password"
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
                className="mt-2 flex min-h-12 w-full items-center justify-center rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-5 py-3 text-sm font-bold text-white shadow-lg transition hover:opacity-95 disabled:opacity-60"
              >
                {submitting ? "Signing In..." : "Sign In"}
              </button>

              <Link
                href="/demo"
                className="flex min-h-11 w-full items-center justify-center rounded-xl border border-[var(--border-glass)] bg-[var(--bg-lavender)]/70 px-5 py-2.5 text-sm font-bold text-[#6D28D9] transition hover:border-[#8B5CF6] dark:text-[#C4B5FD]"
              >
                Demo Login (Select Admin / Faculty / Student)
              </Link>
            </form>
          )}

          <p className="mt-6 text-center text-xs text-[var(--text-muted)]">
            Protected by Argon2id hashing, HTTP-only session cookies, CSRF verification &amp; server-side RBAC.
            <br />
            <span className="font-semibold text-[#6D28D9] dark:text-[#C4B5FD]">Developed by GVN Company</span>
          </p>
        </div>
      </main>
    </div>
  );
}
