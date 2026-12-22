"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import {
  Award,
  Bell,
  BookOpen,
  Bot,
  Building2,
  CalendarClock,
  CheckCircle2,
  CreditCard,
  FileCheck2,
  FlaskConical,
  GraduationCap,
  LayoutDashboard,
  Search,
  Users,
} from "lucide-react";
import { apiFetch, CurrentUser } from "@/lib/api";
import { NavTab, PortalShell } from "@/components/layout/PortalShell";
import { DataTable } from "@/components/ui/DataTable";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { DigitalTwinPanel } from "@/components/campus/DigitalTwinPanel";

interface StudentDashboard {
  profile: {
    id: number;
    student_code: string;
    full_name: string;
    email: string;
    department: string;
    course: string;
    semester: string;
    cgpa: number;
    reward_points: number;
    parent_notifications_consent: boolean;
  };
  digital_identity: {
    wallet_id: string;
    rfid_cards: { id: number; card_uid: string; status: string }[];
  };
  intelligence: {
    attendance_percentage: number;
    total_recorded_sessions: number;
    assessment_average: number;
    risk_level: string;
    explainable_drivers: string[];
    student_recommendations: string[];
    disclaimer: string;
  };
  unread_notifications_count: number;
  recent_notifications: { id: number; title: string; message: string; category: string; is_read: boolean; created_at: string }[];
  recent_attendance: { id: number; subject_code: string; status: string; source: string; marked_at: string }[];
  badges: { code: string; name: string; description: string; points: number }[];
}

async function bookLabAssetSlot(assetId: number) {
  const start = new Date(Date.now() + 3600 * 1000);
  const end = new Date(Date.now() + 7200 * 1000);
  return apiFetch("/api/campus/labs/bookings", {
    method: "POST",
    body: JSON.stringify({
      asset_id: assetId,
      start_time: start.toISOString(),
      end_time: end.toISOString(),
      purpose: "Course lab experimentation",
    }),
  });
}

export default function StudentPortalPage() {
  const router = useRouter();
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [dash, setDash] = useState<StudentDashboard | null>(null);
  const [attendance, setAttendance] = useState<{
    overall_percentage: number;
    subject_wise: { subject_code: string; subject_name: string; percentage: number; present: number; total: number }[];
    records: { id: number; subject_code: string; status: string; verification_status: string; source: string; marked_at: string }[];
  } | null>(null);
  const [academics, setAcademics] = useState<{
    results: { id: number; subject_code: string; assessment_name: string; score: number; max_score: number; grade: string }[];
    assignments: { id: number; subject_code: string; title: string; due_date: string; submission_status: string; marks_awarded: number | null }[];
  } | null>(null);
  const [timetable, setTimetable] = useState<{ id: number; day_of_week: string; start_time: string; end_time: string; subject_code: string; subject_name: string; classroom_code: string; building: string }[]>([]);
  const [library, setLibrary] = useState<{
    books: { id: number; rfid_tag_uid?: string | null; title: string; author: string; category: string; shelf_location: string; available_copies: number; total_copies: number }[];
    my_transactions: { id: number; book_title: string; status: string; due_at: string }[];
    research_recommendations: { id: number; title: string; authors: string; category: string; abstract: string; url: string; match_score?: number; match_reason?: string }[];
    analytics?: { total_titles: number; available_copies: number; active_loans: number; rfid_kiosk_scans: number };
  } | null>(null);
  const [resourcePlan, setResourcePlan] = useState<{
    measurement_policy: string;
    rooms: { id: number; room_code: string; building: string; pir_activity: string; led_state: string; scheduled_slots_count: number }[];
  } | null>(null);
  const [facultyComms, setFacultyComms] = useState<{
    faculty_contacts: { user_id: number; full_name: string; email: string; designation: string; office_room: string }[];
    messages: { id: number; sender_name: string; recipient_name: string; message: string; is_mine: boolean; created_at: string }[];
  } | null>(null);
  const [msgRecipientId, setMsgRecipientId] = useState<number>(0);
  const [msgText, setMsgText] = useState("");
  const [labs, setLabs] = useState<{
    assets: { id: number; asset_code: string; name: string; category: string; status: string; classroom_code: string }[];
    bookings: { id: number; asset_id: number; start_time: string; purpose: string; status: string }[];
  } | null>(null);
  const [queues, setQueues] = useState<{ id: number; service_point: string; token_number: string; status: string; estimated_wait_minutes: number; is_mine: boolean }[]>([]);
  const [lostFound, setLostFound] = useState<{ id: number; item_type: string; title: string; description: string; location: string; potential_matches: { id: number; title: string }[] }[]>([]);
  const [teamPosts, setTeamPosts] = useState<{ id: number; title: string; author_name: string; skills_offered: string; skills_needed: string; description: string }[]>([]);
  const [notifications, setNotifications] = useState<{ id: number; title: string; message: string; category: string; is_read: boolean; created_at: string }[]>([]);
  const [notices, setNotices] = useState<{ id: number; title: string; content: string; priority: string; created_at: string }[]>([]);

  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [bookSearch, setBookSearch] = useState("");
  const [aiQuery, setAiQuery] = useState("");
  const [aiMessages, setAiMessages] = useState<{ q: string; a: string; mode: string }[]>([]);
  const [submitModalId, setSubmitModalId] = useState<number | null>(null);
  const [submitText, setSubmitText] = useState("");
  const [teamForm, setTeamForm] = useState({ title: "", skills_offered: "", skills_needed: "", description: "" });
  const [lfForm, setLfForm] = useState({ item_type: "lost", title: "", description: "", location: "", tags: "" });

  const loadAll = useCallback(async (searchQuery = "") => {
    try {
      const me = await apiFetch<CurrentUser>("/api/auth/me");
      if (me.role !== "student") {
        router.push(`/${me.role}`);
        return;
      }
      setUser(me);
      const [d, att, ac, tt, lib, lb, q, lf, tp, nt, ntc, rp, fc] = await Promise.all([
        apiFetch<StudentDashboard>("/api/student/dashboard"),
        apiFetch<typeof attendance>("/api/student/attendance"),
        apiFetch<typeof academics>("/api/student/academics"),
        apiFetch<typeof timetable>("/api/student/timetable"),
        apiFetch<typeof library>(`/api/student/library?q=${encodeURIComponent(searchQuery)}`),
        apiFetch<typeof labs>("/api/campus/labs"),
        apiFetch<typeof queues>("/api/campus/queues"),
        apiFetch<typeof lostFound>("/api/campus/lost-found"),
        apiFetch<typeof teamPosts>("/api/student/team-matching"),
        apiFetch<typeof notifications>("/api/student/notifications"),
        apiFetch<typeof notices>("/api/campus/notices"),
        apiFetch<typeof resourcePlan>("/api/campus/resource-planning"),
        apiFetch<typeof facultyComms>("/api/student/messages"),
      ]);
      setDash(d);
      setAttendance(att);
      setAcademics(ac);
      setTimetable(tt);
      setLibrary(lib);
      setLabs(lb);
      setQueues(q);
      setLostFound(lf);
      setTeamPosts(tp);
      setNotifications(nt);
      setNotices(ntc);
      setResourcePlan(rp);
      setFacultyComms(fc);
      if (fc?.faculty_contacts[0]) {
        setMsgRecipientId((prev) => prev || fc.faculty_contacts[0].user_id);
      }
    } catch {
      router.push("/login");
    }
  }, [router]);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (active) void loadAll();
    });
    return () => {
      active = false;
    };
  }, [loadAll]);

  const handleBorrowBook = async (bookId: number) => {
    const activeCard = dash?.digital_identity.rfid_cards.find((c) => c.status === "active")?.card_uid;
    await apiFetch("/api/student/library/borrow", {
      method: "POST",
      body: JSON.stringify({ book_id: bookId, card_uid: activeCard }),
    });
    setStatusMsg("Book borrowed using your active RFID identity.");
    await loadAll(bookSearch);
  };

  const handleReturnBook = async (txId: number) => {
    await apiFetch(`/api/student/library/return/${txId}`, { method: "POST" });
    setStatusMsg("Book returned to Digital Library.");
    await loadAll(bookSearch);
  };

  const handleAskAssistant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiQuery.trim()) return;
    const q = aiQuery;
    setAiQuery("");
    const res = await apiFetch<{ answer: string; mode: string }>("/api/student/ai-assistant", {
      method: "POST",
      body: JSON.stringify({ question: q }),
    });
    setAiMessages((prev) => [...prev, { q, a: res.answer, mode: res.mode }]);
  };

  const handleSubmitAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!submitModalId) return;
    await apiFetch(`/api/student/assignments/${submitModalId}/submit`, {
      method: "POST",
      body: JSON.stringify({ submission_text: submitText }),
    });
    setSubmitModalId(null);
    setSubmitText("");
    setStatusMsg("Assignment submitted (+20 reward points).");
    await loadAll(bookSearch);
  };

  const handleBookLab = async (assetId: number) => {
    await bookLabAssetSlot(assetId);
    setStatusMsg("Laboratory equipment booked for 1 hour.");
    await loadAll(bookSearch);
  };

  const handleJoinQueue = async (servicePoint: string) => {
    const res = await apiFetch<{ token_number: string }>("/api/campus/queues/join", {
      method: "POST",
      body: JSON.stringify({ service_point: servicePoint }),
    });
    setStatusMsg(`Joined ${servicePoint} queue. Token: ${res.token_number}`);
    await loadAll(bookSearch);
  };

  const handleCreateTeamPost = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/student/team-matching", {
      method: "POST",
      body: JSON.stringify(teamForm),
    });
    setTeamForm({ title: "", skills_offered: "", skills_needed: "", description: "" });
    setStatusMsg("Project team post published.");
    await loadAll(bookSearch);
  };

  const handleLostFoundSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/campus/lost-found", {
      method: "POST",
      body: JSON.stringify(lfForm),
    });
    setLfForm({ item_type: "lost", title: "", description: "", location: "", tags: "" });
    setStatusMsg("Lost & Found report submitted for tag matching.");
    await loadAll(bookSearch);
  };

  const handleToggleParentConsent = async () => {
    if (!dash) return;
    await apiFetch(`/api/student/parent-consent?consent=${!dash.profile.parent_notifications_consent}`, {
      method: "PATCH",
    });
    setStatusMsg("Parent notification consent updated.");
    await loadAll(bookSearch);
  };

  const handleMarkNotifRead = async (notifId: number) => {
    await apiFetch(`/api/student/notifications/${notifId}/read`, { method: "POST" });
    await loadAll(bookSearch);
  };

  const handleSendFacultyMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!msgRecipientId || !msgText.trim()) return;
    await apiFetch("/api/student/messages", {
      method: "POST",
      body: JSON.stringify({ recipient_user_id: msgRecipientId, message: msgText }),
    });
    setMsgText("");
    setStatusMsg("Message sent to faculty.");
    await loadAll(bookSearch);
  };

  if (!user || !dash) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm font-semibold text-[var(--text-muted)]">
        Loading SCIP Student Portal...
      </div>
    );
  }

  const tabs: NavTab[] = [
    { id: "overview", label: "Dashboard & ID Wallet", icon: <LayoutDashboard className="h-4 w-4" aria-hidden="true" /> },
    { id: "attendance", label: "My Attendance", icon: <FileCheck2 className="h-4 w-4" aria-hidden="true" /> },
    { id: "academics", label: "M2: Progress & Faculty Chat", icon: <GraduationCap className="h-4 w-4" aria-hidden="true" /> },
    { id: "timetable", label: "M3: Timetable & Rooms", icon: <CalendarClock className="h-4 w-4" aria-hidden="true" /> },
    { id: "library", label: "M1: Digital Library & AI", icon: <BookOpen className="h-4 w-4" aria-hidden="true" /> },
    { id: "assistant", label: "AI Campus Assistant", icon: <Bot className="h-4 w-4" aria-hidden="true" /> },
    { id: "twin", label: "Digital Twin & Nav", icon: <Building2 className="h-4 w-4" aria-hidden="true" /> },
    { id: "services", label: "Labs, Queue & Teams", icon: <FlaskConical className="h-4 w-4" aria-hidden="true" /> },
    { id: "notifications", label: "Alerts & Consent", icon: <Bell className="h-4 w-4" aria-hidden="true" /> },
  ];

  return (
    <PortalShell
      portalTitle="SCIP Student"
      portalSubtitle={dash.profile.student_code}
      user={user}
      tabs={tabs}
      activeTab={activeTab}
      onTabChange={setActiveTab}
      onRealtimeEvent={() => loadAll(bookSearch)}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-extrabold tracking-tight">
          {tabs.find((t) => t.id === activeTab)?.label}
        </h1>
        {statusMsg && (
          <div role="status" className="inline-flex items-center gap-2 rounded-xl bg-[#10B981]/15 px-3.5 py-2 text-xs font-semibold text-[#047857] dark:text-[#6EE7B7]">
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            {statusMsg}
          </div>
        )}
      </div>

      {activeTab === "overview" && (
        <div className="space-y-6">
          <div className="grid gap-5 lg:grid-cols-12">
            {/* Digital Student Identity Wallet */}
            <div className="rounded-3xl p-6 lg:col-span-5 bg-gradient-to-br from-[#312E81] via-[#6D28D9] to-[#8B5CF6] text-white shadow-xl">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-widest text-purple-200">
                  Digital Student ID Wallet
                </span>
                <CreditCard className="h-5 w-5 text-purple-200" aria-hidden="true" />
              </div>
              <p className="mt-4 text-xl font-extrabold">{dash.profile.full_name}</p>
              <p className="text-xs text-purple-100">
                {dash.profile.student_code} &bull; {dash.profile.course}
              </p>
              <div className="mt-5 rounded-xl bg-white/15 p-3 text-xs space-y-1">
                <p className="font-semibold">Wallet ID: {dash.digital_identity.wallet_id}</p>
                {dash.digital_identity.rfid_cards.map((c) => (
                  <p key={c.id} className="font-mono">
                    RFID UID: {c.card_uid} ({c.status})
                  </p>
                ))}
              </div>
            </div>

            {/* KPIs & Explainable AI Insights */}
            <div className="glass-card p-6 lg:col-span-7 space-y-4">
              <div className="grid grid-cols-3 gap-3">
                <div className="rounded-2xl bg-[var(--bg-lavender)]/70 p-3">
                  <p className="text-xs text-[var(--text-muted)]">Attendance</p>
                  <p className="text-2xl font-extrabold">{dash.intelligence.attendance_percentage}%</p>
                </div>
                <div className="rounded-2xl bg-[var(--bg-lavender)]/70 p-3">
                  <p className="text-xs text-[var(--text-muted)]">CGPA</p>
                  <p className="text-2xl font-extrabold">{dash.profile.cgpa}</p>
                </div>
                <div className="rounded-2xl bg-[var(--bg-lavender)]/70 p-3">
                  <p className="text-xs text-[var(--text-muted)]">Rewards</p>
                  <p className="text-2xl font-extrabold">{dash.profile.reward_points} pts</p>
                </div>
              </div>

              <div className="space-y-1.5">
                <p className="text-xs font-bold flex items-center gap-1.5 text-[#6D28D9] dark:text-[#C4B5FD]">
                  <Bot className="h-4 w-4" aria-hidden="true" />
                  Explainable AI Learning Insights (Risk: {dash.intelligence.risk_level})
                </p>
                <ul className="list-disc pl-5 text-xs space-y-1 text-[var(--text-muted)]">
                  {dash.intelligence.explainable_drivers.map((d, i) => (
                    <li key={i}>{d}</li>
                  ))}
                  {dash.intelligence.student_recommendations.map((r, i) => (
                    <li key={`rec-${i}`} className="font-semibold text-[var(--text-main)]">{r}</li>
                  ))}
                </ul>
                <p className="text-[11px] italic text-[var(--text-muted)]">{dash.intelligence.disclaimer}</p>
              </div>
            </div>
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            <div className="glass-card p-5 space-y-3">
              <h2 className="text-base font-bold flex items-center gap-2">
                <FileCheck2 className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
                Recent Attendance Records
              </h2>
              {dash.recent_attendance.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No attendance sessions recorded yet.</p>
              ) : (
                dash.recent_attendance.map((rec) => (
                  <div key={rec.id} className="flex items-center justify-between rounded-xl bg-[var(--bg-lavender)]/55 px-3.5 py-2.5 text-xs">
                    <div>
                      <p className="font-bold">{rec.subject_code}</p>
                      <p className="text-[var(--text-muted)]">{rec.source} &bull; {new Date(rec.marked_at).toLocaleString()}</p>
                    </div>
                    <span className={`rounded-lg px-2.5 py-1 font-bold uppercase ${rec.status === "present" ? "bg-[#10B981]/15 text-[#059669]" : "bg-[#EF4444]/15 text-[#EF4444]"}`}>
                      {rec.status}
                    </span>
                  </div>
                ))
              )}
            </div>

            <div className="glass-card p-5 space-y-3">
              <h2 className="text-base font-bold flex items-center gap-2">
                <Bell className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
                Notifications ({dash.unread_notifications_count} unread)
              </h2>
              {dash.recent_notifications.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No notifications yet.</p>
              ) : (
                dash.recent_notifications.map((n) => (
                  <div key={n.id} className="flex items-start justify-between gap-3 rounded-xl bg-[var(--bg-lavender)]/55 px-3.5 py-2.5 text-xs">
                    <div>
                      <p className="font-bold">{n.title}</p>
                      <p className="text-[var(--text-muted)]">{n.message}</p>
                    </div>
                    {!n.is_read ? (
                      <button type="button" onClick={() => handleMarkNotifRead(n.id)} className="shrink-0 rounded-lg bg-[#8B5CF6] px-2.5 py-1 font-bold text-white">
                        Mark Read
                      </button>
                    ) : (
                      <span className="shrink-0 text-[var(--text-muted)]">Read</span>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="glass-card p-5 space-y-3">
            <h2 className="text-base font-bold flex items-center gap-2">
              <Award className="h-4 w-4 text-[#F59E0B]" aria-hidden="true" />
              Achievement Badges
            </h2>
            <div className="flex flex-wrap gap-3">
              {dash.badges.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">Complete labs and on-time check-ins to unlock badges.</p>
              ) : (
                dash.badges.map((b) => (
                  <div key={b.code} className="rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-lavender)]/60 px-4 py-2.5 text-xs">
                    <p className="font-bold">{b.name} (+{b.points} pts)</p>
                    <p className="text-[var(--text-muted)]">{b.description}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {activeTab === "attendance" && attendance && (
        <div className="space-y-5">
          <div className="glass-card p-6">
            <h2 className="mb-4 text-base font-bold">Subject-Wise Attendance (%)</h2>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={attendance.subject_wise}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(139,92,246,0.2)" />
                  <XAxis dataKey="subject_code" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Bar dataKey="percentage" fill="#8B5CF6" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
          <DataTable
            caption="Personal attendance history"
            rowKey={(r) => r.id}
            rows={attendance.records}
            columns={[
              { key: "subj", header: "Subject", render: (r) => r.subject_code },
              { key: "status", header: "Status", render: (r) => r.status },
              { key: "ver", header: "Verification", render: (r) => r.verification_status },
              { key: "src", header: "Source", render: (r) => r.source },
              { key: "date", header: "Timestamp", render: (r) => new Date(r.marked_at).toLocaleString() },
            ]}
          />
        </div>
      )}

      {activeTab === "academics" && academics && (
        <div className="space-y-5">
          <DataTable
            caption="Pending & submitted assignments"
            rowKey={(r) => r.id}
            rows={academics.assignments}
            columns={[
              { key: "subj", header: "Subject", render: (r) => r.subject_code },
              { key: "title", header: "Assignment", render: (r) => r.title },
              { key: "due", header: "Due", render: (r) => new Date(r.due_date).toLocaleDateString() },
              { key: "status", header: "Status", render: (r) => r.submission_status },
              {
                key: "act",
                header: "Action",
                render: (r) => (
                  <button
                    type="button"
                    onClick={() => setSubmitModalId(r.id)}
                    className="rounded-lg bg-[#8B5CF6] px-3 py-1 text-xs font-bold text-white"
                  >
                    {r.submission_status === "pending" ? "Submit" : "Update"}
                  </button>
                ),
              },
            ]}
          />
          <DataTable
            caption="Academic assessment results"
            rowKey={(r) => r.id}
            rows={academics.results}
            columns={[
              { key: "subj", header: "Subject", render: (r) => r.subject_code },
              { key: "assess", header: "Assessment", render: (r) => r.assessment_name },
              { key: "score", header: "Score", render: (r) => `${r.score} / ${r.max_score}` },
              { key: "grade", header: "Grade", render: (r) => <span className="font-bold">{r.grade}</span> },
            ]}
          />

          <div className="glass-card p-6 space-y-4">
            <div>
              <h2 className="text-base font-bold">Module 2: Faculty Interaction &amp; Academic Communication</h2>
              <p className="text-xs text-[var(--text-muted)]">
                Message your assigned faculty directly or tap your RFID Student ID Card on the shared ESP32 desk reader for live progress check-in.
              </p>
            </div>
            <div className="max-h-60 space-y-2 overflow-y-auto rounded-2xl bg-[var(--bg-secondary)]/70 p-4">
              {!facultyComms || facultyComms.messages.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No messages yet. Start a conversation with your faculty below.</p>
              ) : (
                facultyComms.messages.map((m) => (
                  <div key={m.id} className={`rounded-xl p-3 text-xs ${m.is_mine ? "bg-[#8B5CF6]/15 ml-6" : "bg-[var(--bg-glass)] mr-6"}`}>
                    <p className="font-bold">{m.is_mine ? "You" : m.sender_name} &rarr; {m.recipient_name}</p>
                    <p className="mt-0.5">{m.message}</p>
                  </div>
                ))
              )}
            </div>
            <form onSubmit={handleSendFacultyMessage} className="grid gap-2 sm:grid-cols-4">
              <select
                aria-label="Select faculty contact"
                className="scip-input"
                value={msgRecipientId}
                onChange={(e) => setMsgRecipientId(Number(e.target.value))}
              >
                {(facultyComms?.faculty_contacts || []).map((fc) => (
                  <option key={fc.user_id} value={fc.user_id}>{fc.full_name} ({fc.office_room})</option>
                ))}
              </select>
              <input
                required
                placeholder="Ask about assignments, attendance, or office hours..."
                className="scip-input sm:col-span-2"
                value={msgText}
                onChange={(e) => setMsgText(e.target.value)}
              />
              <button type="submit" className="min-h-12 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-sm font-bold text-white">
                Send Message
              </button>
            </form>
          </div>
        </div>
      )}

      {activeTab === "timetable" && (
        <div className="space-y-5">
          {resourcePlan && (
            <div className="glass-card p-5 space-y-3">
              <div>
                <h2 className="text-base font-bold">Module 3: Live Classroom PIR &amp; LED Status</h2>
                <p className="text-xs text-[var(--text-muted)]">{resourcePlan.measurement_policy}</p>
              </div>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                {resourcePlan.rooms.map((rm) => (
                  <div key={rm.id} className="rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-secondary)]/65 p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-bold">{rm.room_code}</span>
                      <span
                        className={`inline-block h-3 w-3 rounded-full ${
                          rm.led_state === "occupied"
                            ? "bg-[#EF4444]"
                            : rm.led_state === "idle_waste"
                            ? "bg-[#F59E0B]"
                            : "bg-[#10B981]"
                        }`}
                        title={`LED: ${rm.led_state}`}
                      />
                    </div>
                    <p className="text-[var(--text-muted)]">{rm.building}</p>
                    <p className="font-semibold capitalize">LED: {rm.led_state.replace("_", " ")}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
          <DataTable
            caption="My weekly timetable"
            rowKey={(r) => r.id}
            rows={timetable}
            columns={[
              { key: "day", header: "Day", render: (r) => r.day_of_week },
              { key: "time", header: "Slot", render: (r) => `${r.start_time} - ${r.end_time}` },
              { key: "subj", header: "Subject", render: (r) => `${r.subject_code} (${r.subject_name})` },
              { key: "room", header: "Location", render: (r) => `${r.classroom_code} (${r.building})` },
            ]}
          />
        </div>
      )}

      {activeTab === "library" && library && (
        <div className="space-y-5">
          {library.analytics && (
            <div className="grid gap-3 sm:grid-cols-4">
              {[
                { label: "Library Titles", val: library.analytics.total_titles },
                { label: "Copies Available", val: library.analytics.available_copies },
                { label: "Active Loans", val: library.analytics.active_loans },
                { label: "RFID Kiosk Scans", val: library.analytics.rfid_kiosk_scans },
              ].map((stat) => (
                <div key={stat.label} className="glass-card p-4">
                  <p className="text-xs text-[var(--text-muted)]">{stat.label}</p>
                  <p className="mt-1 text-xl font-extrabold">{stat.val}</p>
                </div>
              ))}
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadAll(bookSearch);
            }}
            className="flex gap-2"
          >
            <input
              aria-label="Search library books"
              value={bookSearch}
              onChange={(e) => setBookSearch(e.target.value)}
              placeholder="Search books by title, author, or category..."
              className="scip-input flex-1"
            />
            <button type="submit" className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-[#6D28D9] px-5 text-sm font-bold text-white">
              <Search className="h-4 w-4" aria-hidden="true" /> Search
            </button>
          </form>

          <DataTable
            caption="Digital library catalog"
            rowKey={(r) => r.id}
            rows={library.books}
            columns={[
              { key: "title", header: "Title", render: (r) => `${r.title} — ${r.author}` },
              { key: "rfid", header: "Book RFID Tag", render: (r) => <span className="font-mono text-xs">{r.rfid_tag_uid || "N/A"}</span> },
              { key: "cat", header: "Category", render: (r) => r.category },
              { key: "shelf", header: "Shelf", render: (r) => r.shelf_location },
              { key: "avail", header: "Available", render: (r) => `${r.available_copies}/${r.total_copies}` },
              {
                key: "borrow",
                header: "RFID Checkout",
                render: (r) => (
                  <button
                    type="button"
                    disabled={r.available_copies < 1}
                    onClick={() => handleBorrowBook(r.id)}
                    className="rounded-lg bg-[#8B5CF6] px-3 py-1 text-xs font-bold text-white disabled:opacity-40"
                  >
                    Borrow
                  </button>
                ),
              },
            ]}
          />

          {library.my_transactions.length > 0 && (
            <DataTable
              caption="My borrowing history"
              rowKey={(r) => r.id}
              rows={library.my_transactions}
              columns={[
                { key: "title", header: "Book", render: (r) => r.book_title },
                { key: "status", header: "Status", render: (r) => r.status },
                { key: "due", header: "Due Date", render: (r) => new Date(r.due_at).toLocaleDateString() },
                {
                  key: "ret",
                  header: "Return",
                  render: (r) =>
                    r.status === "borrowed" ? (
                      <button
                        type="button"
                        onClick={() => handleReturnBook(r.id)}
                        className="rounded-lg bg-[#10B981] px-3 py-1 text-xs font-bold text-white"
                      >
                        Return Book
                      </button>
                    ) : (
                      <span className="text-xs text-[var(--text-muted)]">Returned</span>
                    ),
                },
              ]}
            />
          )}

          <div className="glass-card p-6 space-y-3">
            <h2 className="text-base font-bold">Module 1: Personalized AI Research Recommendations</h2>
            {library.research_recommendations.map((p) => (
              <div key={p.id} className="rounded-2xl bg-[var(--bg-lavender)]/55 p-4 text-sm space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-bold">{p.title}</p>
                  {p.match_score !== undefined && (
                    <span className="rounded-full bg-[#6D28D9] px-2.5 py-0.5 text-xs font-bold text-white">
                      {p.match_score}% Match
                    </span>
                  )}
                </div>
                <p className="text-xs text-[var(--text-muted)]">{p.authors} &bull; {p.category}</p>
                <p className="text-xs">{p.abstract}</p>
                {p.match_reason && (
                  <p className="text-xs font-semibold text-[#6D28D9] dark:text-[#C4B5FD]">
                    Why recommended: {p.match_reason}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === "assistant" && (
        <div className="glass-card p-6 space-y-4">
          <h2 className="text-base font-bold">AI Campus Assistant (Privacy-Scoped)</h2>
          <div className="max-h-80 space-y-3 overflow-y-auto rounded-2xl bg-[var(--bg-secondary)]/75 p-4">
            {aiMessages.length === 0 ? (
              <p className="text-sm text-[var(--text-muted)]">
                Ask about your attendance, timetable, library books, faculty contacts, or lab equipment.
              </p>
            ) : (
              aiMessages.map((m, i) => (
                <div key={i} className="space-y-1.5">
                  <p className="text-xs font-bold text-[#6D28D9] dark:text-[#C4B5FD]">You: {m.q}</p>
                  <p className="rounded-xl bg-[var(--bg-glass)] p-3 text-sm">{m.a}</p>
                </div>
              ))
            )}
          </div>
          <form onSubmit={handleAskAssistant} className="flex gap-2">
            <input
              aria-label="Ask AI Campus Assistant"
              value={aiQuery}
              onChange={(e) => setAiQuery(e.target.value)}
              placeholder="e.g. What is my attendance? or Which library books are available?"
              className="scip-input flex-1"
            />
            <button type="submit" className="min-h-12 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-5 text-sm font-bold text-white">
              Send
            </button>
          </form>
        </div>
      )}

      {activeTab === "twin" && <DigitalTwinPanel />}

      {activeTab === "services" && (
        <div className="space-y-6">
          {labs && (
            <div className="glass-card p-6 space-y-3">
              <h2 className="text-base font-bold">Laboratory Equipment Booking</h2>
              <div className="grid gap-3 md:grid-cols-2">
                {labs.assets.map((a) => (
                  <div key={a.id} className="flex items-center justify-between rounded-2xl border border-[var(--border-glass)] p-4">
                    <div>
                      <p className="font-bold text-sm">{a.name}</p>
                      <p className="text-xs text-[var(--text-muted)]">{a.asset_code} &bull; {a.classroom_code}</p>
                    </div>
                    <button type="button" onClick={() => handleBookLab(a.id)} className="rounded-xl bg-[#8B5CF6] px-3 py-1.5 text-xs font-bold text-white">
                      Book 1h
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="glass-card p-6 space-y-3">
            <h2 className="text-base font-bold">Smart Campus Queue Status</h2>
            <div className="flex flex-wrap gap-2">
              {["Library Desk", "Registrar", "Lab Helpdesk", "Academic Advising"].map((sp) => (
                <button key={sp} type="button" onClick={() => handleJoinQueue(sp)} className="rounded-xl bg-[var(--bg-lavender)] px-3.5 py-2 text-xs font-bold text-[#6D28D9]">
                  Join {sp}
                </button>
              ))}
            </div>
            {queues.map((q) => (
              <div key={q.id} className="flex items-center justify-between rounded-xl bg-[var(--bg-secondary)]/70 px-4 py-2 text-xs">
                <span className="font-mono font-bold">{q.token_number} ({q.service_point})</span>
                <span>{q.status} &bull; ~{q.estimated_wait_minutes} min</span>
              </div>
            ))}
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            <form onSubmit={handleCreateTeamPost} className="glass-card p-5 space-y-3">
              <h2 className="text-base font-bold flex items-center gap-2">
                <Users className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
                AI Project Team Matching
              </h2>
              <input required placeholder="Project title" className="scip-input" value={teamForm.title} onChange={(e) => setTeamForm({ ...teamForm, title: e.target.value })} />
              <input required placeholder="Skills offered (e.g. React, ESP32)" className="scip-input" value={teamForm.skills_offered} onChange={(e) => setTeamForm({ ...teamForm, skills_offered: e.target.value })} />
              <input required placeholder="Skills needed (e.g. ML, FastAPI)" className="scip-input" value={teamForm.skills_needed} onChange={(e) => setTeamForm({ ...teamForm, skills_needed: e.target.value })} />
              <button type="submit" className="min-h-11 w-full rounded-xl bg-[#6D28D9] text-sm font-bold text-white">Post Team Request</button>
              <div className="space-y-2 pt-2">
                {teamPosts.map((p) => (
                  <div key={p.id} className="rounded-xl bg-[var(--bg-lavender)]/50 p-3 text-xs">
                    <p className="font-bold">{p.title} — {p.author_name}</p>
                    <p>Offers: {p.skills_offered} | Needs: {p.skills_needed}</p>
                  </div>
                ))}
              </div>
            </form>

            <form onSubmit={handleLostFoundSubmit} className="glass-card p-5 space-y-3">
              <h2 className="text-base font-bold">Smart Lost & Found</h2>
              <select className="scip-input" value={lfForm.item_type} onChange={(e) => setLfForm({ ...lfForm, item_type: e.target.value })}>
                <option value="lost">Lost Item</option>
                <option value="found">Found Item</option>
              </select>
              <input required placeholder="Item title" className="scip-input" value={lfForm.title} onChange={(e) => setLfForm({ ...lfForm, title: e.target.value })} />
              <input required placeholder="Location" className="scip-input" value={lfForm.location} onChange={(e) => setLfForm({ ...lfForm, location: e.target.value })} />
              <input placeholder="Matching tags (e.g. bottle,purple,101)" className="scip-input" value={lfForm.tags} onChange={(e) => setLfForm({ ...lfForm, tags: e.target.value })} />
              <textarea required placeholder="Description" className="scip-input min-h-20" value={lfForm.description} onChange={(e) => setLfForm({ ...lfForm, description: e.target.value })} />
              <button type="submit" className="min-h-11 w-full rounded-xl bg-[#6D28D9] text-sm font-bold text-white">Report Item</button>
              <div className="space-y-2 pt-2">
                {lostFound.map((lf) => (
                  <div key={lf.id} className="rounded-xl bg-[var(--bg-lavender)]/50 p-3 text-xs">
                    <p className="font-bold uppercase">[{lf.item_type}] {lf.title}</p>
                    <p className="text-[var(--text-muted)]">{lf.location} — {lf.description}</p>
                    {lf.potential_matches.length > 0 && (
                      <p className="mt-1 font-semibold text-[#10B981]">
                        Potential matches: {lf.potential_matches.map((m) => m.title).join(", ")}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </form>
          </div>
        </div>
      )}

      {activeTab === "notifications" && (
        <div className="space-y-5">
          <div className="glass-card p-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold">Parent Notification Consent</h2>
              <p className="text-xs text-[var(--text-muted)]">
                Control whether attendance/academic alerts may be shared with your registered guardian email.
              </p>
            </div>
            <button
              type="button"
              onClick={handleToggleParentConsent}
              className={`min-h-11 rounded-xl px-4 text-xs font-bold text-white ${
                dash.profile.parent_notifications_consent ? "bg-[#10B981]" : "bg-[#64748B]"
              }`}
            >
              {dash.profile.parent_notifications_consent ? "Consent Enabled" : "Consent Disabled"}
            </button>
          </div>
          <div className="space-y-2">
            <h2 className="text-base font-bold">Direct Notifications</h2>
            {notifications.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">No notifications yet.</p>
            ) : (
              notifications.map((n) => (
                <div key={n.id} className="glass-card flex items-start justify-between gap-3 p-4 text-sm">
                  <div>
                    <p className="font-bold">{n.title}</p>
                    <p className="text-xs text-[var(--text-muted)]">{n.message}</p>
                  </div>
                  {!n.is_read ? (
                    <button
                      type="button"
                      onClick={() => handleMarkNotifRead(n.id)}
                      className="shrink-0 rounded-xl bg-[#8B5CF6] px-3 py-1.5 text-xs font-bold text-white"
                    >
                      Mark Read
                    </button>
                  ) : (
                    <span className="shrink-0 text-xs text-[var(--text-muted)]">Read</span>
                  )}
                </div>
              ))
            )}
          </div>

          <div className="space-y-2">
            <h2 className="text-base font-bold">Campus Academic Notice Board</h2>
            {notices.map((n) => (
              <div key={n.id} className="glass-card p-4 text-sm">
                <div className="flex items-center justify-between">
                  <p className="font-bold">{n.title}</p>
                  <span className="rounded-lg bg-[var(--bg-lavender)] px-2.5 py-0.5 text-xs font-semibold">{n.priority}</span>
                </div>
                <p className="mt-1 text-xs text-[var(--text-muted)]">{n.content}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      <ModalDialog open={submitModalId !== null} onClose={() => setSubmitModalId(null)} title="Submit Assignment">
        <form onSubmit={handleSubmitAssignment} className="space-y-3">
          <label htmlFor="asg-sub-txt" className="block text-xs font-semibold">Submission Summary / Repo Link</label>
          <textarea id="asg-sub-txt" required minLength={5} className="scip-input min-h-28" value={submitText} onChange={(e) => setSubmitText(e.target.value)} />
          <button type="submit" className="min-h-11 w-full rounded-xl bg-[#6D28D9] text-sm font-bold text-white">Submit Work</button>
        </form>
      </ModalDialog>
    </PortalShell>
  );
}
