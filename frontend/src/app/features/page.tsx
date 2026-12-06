import { PublicNavbar } from "@/components/ui/PublicNavbar";
import Link from "next/link";

const MODULES = [
  { name: "ESP32 + RC522 RFID Attendance", desc: "Wi-Fi authenticated scans, duplicate blocking, lost-card deactivation, OLED/buzzer feedback, and LittleFS offline batch sync." },
  { name: "PIR Smart Classroom Activity", desc: "Motion/activity detection timelines, unused room identification, and HVAC energy-saving insights." },
  { name: "Explainable AI Student Intelligence", desc: "Attendance shortage risk indicators, performance trajectories, and personalized resource suggestions." },
  { name: "AI Campus Assistant", desc: "Server-side LLM/knowledge integration with strict RBAC privacy guards." },
  { name: "Digital Twin & Indoor Navigation", desc: "Interactive campus room map, live device telemetry, and turn-by-turn walking directions." },
  { name: "Smart Digital Library", desc: "Catalog search, RFID-linked book checkout & returns, and curated AI research paper recommendations." },
  { name: "Constraint-Based Timetable", desc: "Collision detection across faculty, classrooms, and time slots with automated scheduling." },
  { name: "Smart Campus Services", desc: "Lab equipment booking, queue tokens, lost & found tag matching, project team matching, and emergency alerts." },
  { name: "Automated PDF & Hash-Chained Audits", desc: "Exportable PDF attendance reports and SHA-256 tamper-evident audit verification." },
];

export default function FeaturesPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <PublicNavbar />
      <main id="main-content" tabIndex={-1} className="mx-auto max-w-6xl flex-1 px-4 py-12 sm:px-6 space-y-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-3xl font-extrabold tracking-tight">Platform Capabilities</h1>
            <p className="mt-2 text-sm text-[var(--text-muted)]">
              End-to-end integration across hardware, database, AI services, and three dedicated portals.
            </p>
          </div>
          <Link
            href="/login"
            className="inline-flex min-h-11 items-center rounded-xl bg-[#6D28D9] px-5 py-2.5 text-sm font-bold text-white"
          >
            Open Portals
          </Link>
        </div>

        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {MODULES.map((m) => (
            <article key={m.name} className="glass-card glass-card-interactive p-6">
              <h2 className="text-base font-bold text-[#6D28D9] dark:text-[#C4B5FD]">{m.name}</h2>
              <p className="mt-2 text-sm leading-relaxed text-[var(--text-muted)]">{m.desc}</p>
            </article>
          ))}
        </div>
      </main>
    </div>
  );
}
