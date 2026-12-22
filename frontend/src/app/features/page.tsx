import { PublicNavbar } from "@/components/ui/PublicNavbar";
import Link from "next/link";
import { BookOpen, CalendarClock, Cpu, GraduationCap } from "lucide-react";

const CORE_MODULES = [
  {
    code: "Module 1",
    name: "Smart Digital Library & Research Recommendation System",
    hardware: "ESP32 • RC522 RFID Reader • RFID Tags/Cards • OLED Display • Buzzer",
    desc: "Self-service RFID library kiosk pairs student ID cards and RFID-tagged books for instant borrow/return with OLED and buzzer feedback, library analytics, and personalized AI research paper recommendations.",
    icon: <BookOpen className="h-5 w-5 text-[#8B5CF6]" aria-hidden="true" />,
  },
  {
    code: "Module 2",
    name: "Student Progress, Faculty Interaction & Academic Communication Portal",
    hardware: "Laptop/PC • Shared ESP32 + RC522 RFID Reader • RFID Student ID Cards",
    desc: "Students tap their RFID ID card on the shared reader to log attendance or check in at the faculty progress desk, streaming live academic progress to the faculty Laptop/PC portal alongside two-way student-faculty messaging and notices.",
    icon: <GraduationCap className="h-5 w-5 text-[#6D28D9]" aria-hidden="true" />,
  },
  {
    code: "Module 3",
    name: "Smart Academic Resource Planning & Timetable Management System",
    hardware: "ESP32 • PIR Motion Sensor • LED Indicators (Green/Red/Amber) • OLED Display",
    desc: "Constraint-based conflict-free timetable solver paired with real-time PIR classroom activity sensing that drives room LED availability indicators (Available, Occupied, Idle Waste) and OLED displays across campus blocks.",
    icon: <CalendarClock className="h-5 w-5 text-[#10B981]" aria-hidden="true" />,
  },
];

const EXTRA_CAPABILITIES = [
  { name: "Digital Twin & Indoor Navigation", desc: "Interactive campus map across Sunflower, Mechanical, AS, IB blocks & Digital Library with turn-by-turn directions." },
  { name: "Privacy-Scoped AI Campus Assistant", desc: "Server-side LLM/knowledge integration with strict RBAC privacy guards." },
  { name: "Tamper-Evident Audits & PDF Reports", desc: "SHA-256 hash-chained attendance/audit logs and downloadable PDF reports." },
  { name: "Campus What-If Simulator", desc: "Model HVAC energy savings and room capacity headroom from PIR activity data." },
  { name: "Lab Booking, Queues & Lost/Found", desc: "Reserve laboratory equipment, join service queues, and match lost/found items by tags." },
  { name: "Unified Role-Based Portals", desc: "Single secure login routing Admin, Faculty, and Student accounts automatically." },
];

export default function FeaturesPage() {
  return (
    <div className="flex min-h-screen flex-col">
      <PublicNavbar />
      <main id="main-content" tabIndex={-1} className="mx-auto max-w-6xl flex-1 px-4 py-12 sm:px-6 space-y-10">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-3xl font-extrabold tracking-tight">SCIP Hardware &amp; Software Modules</h1>
            <p className="mt-2 text-sm text-[var(--text-muted)]">
              Arranged into three integrated hardware-to-cloud modules across Sunflower, Mechanical, AS, IB blocks &amp; Digital Library.
            </p>
          </div>
          <Link
            href="/login"
            className="inline-flex min-h-11 items-center rounded-xl bg-[#6D28D9] px-5 py-2.5 text-sm font-bold text-white"
          >
            Open Portals
          </Link>
        </div>

        <section aria-label="Core Hardware Modules" className="grid gap-6 md:grid-cols-3">
          {CORE_MODULES.map((m) => (
            <article key={m.code} className="glass-card glass-card-interactive p-6 flex flex-col justify-between space-y-4">
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="rounded-full bg-[var(--bg-lavender)] px-3 py-1 text-xs font-extrabold text-[#6D28D9] dark:text-[#C4B5FD]">
                    {m.code}
                  </span>
                  {m.icon}
                </div>
                <h2 className="text-lg font-extrabold leading-snug">{m.name}</h2>
                <p className="text-sm leading-relaxed text-[var(--text-muted)]">{m.desc}</p>
              </div>
              <div className="rounded-xl border border-[var(--border-glass)] bg-[var(--bg-secondary)]/70 p-3 text-xs">
                <p className="font-bold flex items-center gap-1.5 text-[#312E81] dark:text-[#C4B5FD]">
                  <Cpu className="h-3.5 w-3.5" aria-hidden="true" /> Hardware Components
                </p>
                <p className="mt-1 text-[var(--text-muted)]">{m.hardware}</p>
              </div>
            </article>
          ))}
        </section>

        <section className="space-y-4">
          <h2 className="text-xl font-extrabold tracking-tight">Additional Smart Campus Services</h2>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {EXTRA_CAPABILITIES.map((m) => (
              <article key={m.name} className="glass-card p-5">
                <h3 className="text-base font-bold text-[#6D28D9] dark:text-[#C4B5FD]">{m.name}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[var(--text-muted)]">{m.desc}</p>
              </article>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
