import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BookOpen,
  BrainCircuit,
  Building2,
  CalendarClock,
  Cpu,
  GraduationCap,
  Lock,
  Radio,
  ShieldCheck,
  Users,
} from "lucide-react";
import { PublicNavbar } from "@/components/ui/PublicNavbar";

export default function LandingPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <PublicNavbar />

      <main id="main-content" tabIndex={-1} className="flex-1">
        {/* Hero */}
        <section className="mx-auto max-w-7xl px-4 pt-12 pb-16 sm:px-6 lg:pt-20">
          <div className="grid items-center gap-10 lg:grid-cols-12">
            <div className="lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-[var(--border-glass)] bg-[var(--bg-glass)] px-4 py-1.5 text-xs font-semibold text-[#6D28D9] dark:text-[#C4B5FD]">
                <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
                <span>IoT + RFID + Explainable AI + Digital Twin Campus</span>
              </div>

              <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl lg:text-6xl leading-[1.08]">
                Smart Campus{" "}
                <span className="bg-gradient-to-r from-[#8B5CF6] via-[#6D28D9] to-[#312E81] bg-clip-text text-transparent dark:from-[#C4B5FD] dark:to-[#8B5CF6]">
                  Intelligence Platform
                </span>
              </h1>

              <p className="text-lg font-semibold text-[#6D28D9] dark:text-[#C4B5FD]">
                One Campus. One Platform. Infinite Possibilities.
              </p>

              <p className="max-w-2xl text-base leading-relaxed text-[var(--text-muted)]">
                SCIP bridges physical campus infrastructure with digital academic services—combining
                ESP32 + RC522 RFID attendance nodes, PIR classroom activity sensing, conflict-free
                constraint scheduling, smart digital library workflows, and role-scoped AI guidance.
              </p>

              <div className="flex flex-wrap gap-3 pt-2">
                <Link
                  href="/login"
                  className="inline-flex min-h-12 items-center gap-2 rounded-2xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-6 py-3 text-sm font-bold text-white shadow-lg transition hover:opacity-95"
                >
                  Launch Portal Sign In
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  href="/demo"
                  className="inline-flex min-h-12 items-center gap-2 rounded-2xl border border-[#8B5CF6]/50 bg-[var(--bg-lavender)]/70 px-6 py-3 text-sm font-bold text-[#6D28D9] transition hover:border-[#6D28D9] dark:text-[#C4B5FD]"
                >
                  Demo Login
                </Link>
                <Link
                  href="/features"
                  className="inline-flex min-h-12 items-center gap-2 rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-glass)] px-6 py-3 text-sm font-bold transition hover:border-[#8B5CF6]"
                >
                  Explore Platform Capabilities
                </Link>
              </div>
            </div>

            {/* Live Architecture Card */}
            <div className="lg:col-span-5">
              <div className="glass-card p-6 space-y-4">
                <div className="flex items-center justify-between border-b border-[var(--border-glass)] pb-3">
                  <span className="text-sm font-bold">Campus Edge-to-Cloud Fabric</span>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-[#10B981]/15 px-3 py-1 text-xs font-semibold text-[#059669] dark:text-[#34D399]">
                    <Radio className="h-3.5 w-3.5" aria-hidden="true" />
                    ESP32 + FastAPI + WS
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  {[
                    {
                      icon: <Cpu className="h-5 w-5 text-[#8B5CF6]" aria-hidden="true" />,
                      title: "ESP32 + RC522",
                      desc: "SPI RFID scan, OLED feedback & LittleFS offline sync",
                    },
                    {
                      icon: <Activity className="h-5 w-5 text-[#10B981]" aria-hidden="true" />,
                      title: "PIR Activity",
                      desc: "Motion activity & HVAC eco-cutoff telemetry",
                    },
                    {
                      icon: <BrainCircuit className="h-5 w-5 text-[#6D28D9]" aria-hidden="true" />,
                      title: "Explainable AI",
                      desc: "Early shortage risk & scoped Campus Assistant",
                    },
                    {
                      icon: <ShieldCheck className="h-5 w-5 text-[#312E81] dark:text-[#C4B5FD]" aria-hidden="true" />,
                      title: "Tamper-Evident",
                      desc: "SHA-256 hash-chained attendance & audit logs",
                    },
                  ].map((item) => (
                    <div
                      key={item.title}
                      className="rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-lavender)]/45 p-3.5"
                    >
                      <div className="mb-2">{item.icon}</div>
                      <p className="text-sm font-bold">{item.title}</p>
                      <p className="mt-1 text-xs text-[var(--text-muted)]">{item.desc}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Three Dedicated Portals */}
        <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
          <div className="mb-8 max-w-2xl">
            <h2 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
              Three Dedicated Role-Based Portals
            </h2>
            <p className="mt-2 text-sm text-[var(--text-muted)]">
              Every user signs into an isolated, server-authorized experience with Argon2id
              authentication and strict record scoping.
            </p>
          </div>

          <div className="grid gap-6 md:grid-cols-3">
            <article className="glass-card glass-card-interactive flex flex-col justify-between p-6">
              <div>
                <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-[#312E81] to-[#6D28D9] text-white">
                  <Lock className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="text-lg font-bold">Admin Command Portal</h3>
                <p className="mt-2 text-sm text-[var(--text-muted)]">
                  Manage students (including CSV import), faculty, RFID card issuance & blocking,
                  ESP32 hardware health, constraint timetables, backups, and tamper-evident audits.
                </p>
              </div>
              <Link
                href="/login"
                className="mt-6 inline-flex items-center gap-1.5 text-sm font-bold text-[#6D28D9] hover:underline dark:text-[#C4B5FD]"
              >
                Sign In to Admin Portal <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </article>

            <article className="glass-card glass-card-interactive flex flex-col justify-between p-6">
              <div>
                <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-[#8B5CF6] to-[#6D28D9] text-white">
                  <Users className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="text-lg font-bold">Faculty Teaching Portal</h3>
                <p className="mt-2 text-sm text-[var(--text-muted)]">
                  Start supervised or instant RFID attendance sessions, monitor shortage early-warning
                  alerts, manage assignments & grades, post notices, and export PDF reports.
                </p>
              </div>
              <Link
                href="/login"
                className="mt-6 inline-flex items-center gap-1.5 text-sm font-bold text-[#6D28D9] hover:underline dark:text-[#C4B5FD]"
              >
                Sign In to Faculty Portal <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </article>

            <article className="glass-card glass-card-interactive flex flex-col justify-between p-6">
              <div>
                <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-[#C4B5FD] to-[#8B5CF6] text-[#1E1B4B]">
                  <GraduationCap className="h-5 w-5" aria-hidden="true" />
                </div>
                <h3 className="text-lg font-bold">Student Intelligence Portal</h3>
                <p className="mt-2 text-sm text-[var(--text-muted)]">
                  Access your Digital ID Wallet, live attendance & subject breakdowns, Digital Library,
                  AI Assistant, Digital Twin & Indoor Navigation, Lab Booking, and Team Matching.
                </p>
              </div>
              <Link
                href="/login"
                className="mt-6 inline-flex items-center gap-1.5 text-sm font-bold text-[#6D28D9] hover:underline dark:text-[#C4B5FD]"
              >
                Sign In to Student Portal <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </article>
          </div>
        </section>

        {/* Core Modules Grid */}
        <section className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
          <div className="glass-card p-6 sm:p-8">
            <h2 className="mb-6 text-2xl font-extrabold tracking-tight">
              Unified Smart Campus Services
            </h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {[
                {
                  icon: <Building2 className="h-5 w-5 text-[#8B5CF6]" aria-hidden="true" />,
                  title: "Digital Twin & Indoor Navigation",
                  text: "Interactive building floorplan with live PIR activity state and room-to-room directions.",
                },
                {
                  icon: <BookOpen className="h-5 w-5 text-[#6D28D9]" aria-hidden="true" />,
                  title: "Smart Digital Library",
                  text: "RFID-linked book checkout, returns, due-date alerts, and AI research recommendations.",
                },
                {
                  icon: <CalendarClock className="h-5 w-5 text-[#10B981]" aria-hidden="true" />,
                  title: "Constraint Timetable Engine",
                  text: "Detects faculty, room, and slot collisions with automated conflict-free scheduling.",
                },
              ].map((m) => (
                <div
                  key={m.title}
                  className="rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-secondary)]/70 p-4"
                >
                  <div className="mb-2">{m.icon}</div>
                  <h3 className="text-base font-bold">{m.title}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-[var(--text-muted)]">{m.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="mt-10 border-t border-[var(--border-glass)] px-4 py-6 text-center text-xs text-[var(--text-muted)]">
        Smart Campus Intelligence Platform (SCIP) &mdash; One Campus. One Platform. Infinite Possibilities. &bull; Developed by{" "}
        <span className="font-bold text-[#6D28D9] dark:text-[#C4B5FD]">GVN Company</span>
      </footer>
    </div>
  );
}
