import { PublicNavbar } from "@/components/ui/PublicNavbar";
import { Cpu, Database, Lock, ShieldCheck } from "lucide-react";

export default function AboutPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <PublicNavbar />
      <main id="main-content" tabIndex={-1} className="mx-auto max-w-5xl flex-1 px-4 py-12 sm:px-6 space-y-8">
        <section className="glass-card p-8 space-y-4">
          <h1 className="text-3xl font-extrabold tracking-tight">About SCIP</h1>
          <p className="text-base leading-relaxed text-[var(--text-muted)]">
            The Smart Campus Intelligence Platform (SCIP), developed by{" "}
            <span className="font-bold text-[#6D28D9] dark:text-[#C4B5FD]">GVN Company</span>, is an
            original, end-to-end academic and IoT operations platform built to connect physical
            classrooms, laboratories, and libraries with secure digital services.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-2">
          {[
            {
              icon: <Lock className="h-5 w-5 text-[#8B5CF6]" aria-hidden="true" />,
              title: "Zero Universal Backdoors",
              body: "Admin accounts are provisioned via dedicated CLI/environment setup; faculty and student accounts are created by authorized administrators with Argon2id hashing and optional TOTP 2FA.",
            },
            {
              icon: <Cpu className="h-5 w-5 text-[#6D28D9]" aria-hidden="true" />,
              title: "Honest IoT Telemetry",
              body: "RFID scans require active session validation and support supervised verification. PIR sensors strictly report motion/activity detection rather than claiming exact headcounts.",
            },
            {
              icon: <Database className="h-5 w-5 text-[#10B981]" aria-hidden="true" />,
              title: "Tamper-Evident Auditability",
              body: "Attendance records and system audit logs maintain a SHA-256 hash chain so post-hoc edits require explicit reason codes and preserve verifiable integrity.",
            },
            {
              icon: <ShieldCheck className="h-5 w-5 text-[#312E81] dark:text-[#C4B5FD]" aria-hidden="true" />,
              title: "Privacy-First AI",
              body: "Student analytics provide explainable indicators with advisory disclaimers. The AI Campus Assistant enforces server-side RBAC so private records never cross student boundaries.",
            },
          ].map((item) => (
            <article key={item.title} className="glass-card p-6 space-y-2">
              <div>{item.icon}</div>
              <h2 className="text-lg font-bold">{item.title}</h2>
              <p className="text-sm leading-relaxed text-[var(--text-muted)]">{item.body}</p>
            </article>
          ))}
        </section>
      </main>
    </div>
  );
}
