"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Bell,
  BookOpen,
  Bot,
  Building2,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  Download,
  FileCheck2,
  LayoutDashboard,
  Radio,
  ShieldAlert,
  Users,
} from "lucide-react";
import { API_BASE, apiFetch, CurrentUser } from "@/lib/api";
import { NavTab, PortalShell } from "@/components/layout/PortalShell";
import { DataTable } from "@/components/ui/DataTable";
import { DigitalTwinPanel } from "@/components/campus/DigitalTwinPanel";

interface FacultyDashboard {
  profile: {
    id: number;
    employee_code: string;
    full_name: string;
    email: string;
    department: string;
    designation: string;
    office_room: string;
    specialization: string;
  };
  assigned_subjects: { id: number; code: string; name: string; credits: number; is_lab: boolean }[];
  active_sessions: {
    id: number;
    subject_code: string;
    classroom_code: string;
    requires_supervised_verification: boolean;
    started_at: string;
  }[];
  shortage_alerts: {
    student_id: number;
    student_code: string;
    student_name: string;
    attendance_percentage: number;
    risk_level: string;
  }[];
  authorized_student_count: number;
  recent_attendance: {
    id: number;
    student_code: string;
    student_name: string;
    subject_code: string;
    status: string;
    marked_at: string;
  }[];
  notifications: {
    id: number;
    title: string;
    message: string;
    category: string;
    is_read: boolean;
    created_at: string;
  }[];
}

interface AttendanceRecordRow {
  id: number;
  session_id: number;
  student_code: string;
  student_name: string;
  subject_code: string;
  status: string;
  verification_status: string;
  source: string;
  marked_at: string;
}

interface AuthorizedStudent {
  id: number;
  student_code: string;
  full_name: string;
  email: string;
  cgpa: number;
  intelligence: {
    attendance_percentage: number;
    risk_level: string;
    explainable_drivers: string[];
    faculty_interventions: string[];
    disclaimer: string;
  };
}

interface AssignmentRow {
  id: number;
  subject_code: string;
  title: string;
  description: string;
  due_date: string;
  max_marks: number;
  submissions_count: number;
}

interface TimetableRow {
  id: number;
  day_of_week: string;
  start_time: string;
  end_time: string;
  subject_code: string;
  subject_name: string;
  classroom_code: string;
  session_type: string;
}

export default function FacultyPortalPage() {
  const router = useRouter();
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [dash, setDash] = useState<FacultyDashboard | null>(null);
  const [records, setRecords] = useState<AttendanceRecordRow[]>([]);
  const [students, setStudents] = useState<AuthorizedStudent[]>([]);
  const [assignments, setAssignments] = useState<AssignmentRow[]>([]);
  const [timetable, setTimetable] = useState<TimetableRow[]>([]);
  const [notices, setNotices] = useState<{ id: number; title: string; content: string; priority: string; created_at: string }[]>([]);
  const [rooms, setRooms] = useState<{ id: number; room_code: string; name: string }[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  // Forms
  const [sessSubjectId, setSessSubjectId] = useState<number>(0);
  const [sessRoomId, setSessRoomId] = useState<number>(0);
  const [supervised, setSupervised] = useState(false);

  const [assignForm, setAssignForm] = useState({ subject_id: 0, title: "", description: "", due_date: "", max_marks: 100 });
  const [noticeForm, setNoticeForm] = useState({ title: "", content: "", priority: "normal" });
  const [directNotif, setDirectNotif] = useState({ title: "", message: "", audience: "students_and_admins" });
  const [aiQuestion, setAiQuestion] = useState("");
  const [aiChat, setAiChat] = useState<{ q: string; a: string; mode: string }[]>([]);
  const [kioskCheckin, setKioskCheckin] = useState<{
    student_code: string;
    student_name: string;
    attendance_percentage: number;
    cgpa: number;
    risk_level: string;
    pending_assignments: number;
    checked_in_at: string;
  } | null>(null);
  const [facMessages, setFacMessages] = useState<{
    student_contacts: { user_id: number; full_name: string; student_code: string; email: string }[];
    messages: { id: number; sender_name: string; recipient_name: string; message: string; is_mine: boolean; created_at: string }[];
  } | null>(null);
  const [msgStudentId, setMsgStudentId] = useState<number>(0);
  const [msgText, setMsgText] = useState("");
  const [resourcePlan, setResourcePlan] = useState<{
    rooms: { id: number; room_code: string; building: string; led_state: string; pir_activity: string }[];
  } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const me = await apiFetch<CurrentUser>("/api/auth/me");
      if (me.role !== "faculty") {
        router.push(`/${me.role}`);
        return;
      }
      setUser(me);
      const [d, rec, stu, asg, tt, ntc, twin, msgs, rp] = await Promise.all([
        apiFetch<FacultyDashboard>("/api/faculty/dashboard"),
        apiFetch<AttendanceRecordRow[]>("/api/faculty/attendance/records"),
        apiFetch<AuthorizedStudent[]>("/api/faculty/students"),
        apiFetch<AssignmentRow[]>("/api/faculty/assignments"),
        apiFetch<TimetableRow[]>("/api/faculty/timetable"),
        apiFetch<{ id: number; title: string; content: string; priority: string; created_at: string }[]>("/api/campus/notices"),
        apiFetch<{ rooms: { id: number; room_code: string; name: string }[] }>("/api/campus/digital-twin"),
        apiFetch<typeof facMessages>("/api/faculty/messages"),
        apiFetch<typeof resourcePlan>("/api/campus/resource-planning"),
      ]);
      setDash(d);
      setRecords(rec);
      setStudents(stu);
      setAssignments(asg);
      setTimetable(tt);
      setNotices(ntc);
      setRooms(twin.rooms);
      setFacMessages(msgs);
      setResourcePlan(rp);
      if (msgs?.student_contacts[0]) {
        setMsgStudentId((prev) => prev || msgs.student_contacts[0].user_id);
      }
      if (d.assigned_subjects[0]) {
        setSessSubjectId((prev) => prev || d.assigned_subjects[0].id);
        setAssignForm((f) => ({ ...f, subject_id: f.subject_id || d.assigned_subjects[0].id }));
      }
      if (twin.rooms[0]) {
        setSessRoomId((prev) => prev || twin.rooms[0].id);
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

  const handleStartSession = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/faculty/attendance/sessions", {
      method: "POST",
      body: JSON.stringify({
        subject_id: sessSubjectId,
        classroom_id: sessRoomId,
        requires_supervised_verification: supervised,
      }),
    });
    setStatusMsg("Live RFID attendance session started.");
    await loadAll();
  };

  const handleCloseSession = async (id: number) => {
    await apiFetch(`/api/faculty/attendance/sessions/${id}/close`, { method: "POST" });
    setStatusMsg("Attendance session closed.");
    await loadAll();
  };

  const handleVerifySupervision = async (recId: number) => {
    await apiFetch(`/api/faculty/attendance/records/${recId}/verify-supervised`, { method: "POST" });
    setStatusMsg("Physical presence verified by faculty.");
    await loadAll();
  };

  const handleCreateAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/faculty/assignments", {
      method: "POST",
      body: JSON.stringify({
        ...assignForm,
        due_date: new Date(assignForm.due_date || Date.now() + 86400000 * 7).toISOString(),
      }),
    });
    setAssignForm({ ...assignForm, title: "", description: "" });
    setStatusMsg("Assignment published.");
    await loadAll();
  };

  const handlePostNotice = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch<{ notified_users: number }>("/api/faculty/notices", {
      method: "POST",
      body: JSON.stringify(noticeForm),
    });
    setNoticeForm({ title: "", content: "", priority: "normal" });
    setStatusMsg(`Notice posted & notification delivered to ${res.notified_users} student/admin user(s).`);
    await loadAll();
  };

  const handleSendDirectNotif = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch<{ recipients: number }>("/api/campus/notifications/send", {
      method: "POST",
      body: JSON.stringify({ ...directNotif, category: "general", is_essential: true }),
    });
    setDirectNotif({ title: "", message: "", audience: "students_and_admins" });
    setStatusMsg(`Notification delivered to ${res.recipients} user(s).`);
    await loadAll();
  };

  const handleAskAssistant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiQuestion.trim()) return;
    const q = aiQuestion;
    setAiQuestion("");
    const res = await apiFetch<{ answer: string; mode: string }>("/api/faculty/ai-assistant", {
      method: "POST",
      body: JSON.stringify({ question: q }),
    });
    setAiChat((prev) => [...prev, { q, a: res.answer, mode: res.mode }]);
  };

  const handleMarkNotifRead = async (notifId: number) => {
    await apiFetch(`/api/campus/notifications/${notifId}/read`, { method: "POST" });
    await loadAll();
  };

  const handleSendStudentMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!msgStudentId || !msgText.trim()) return;
    await apiFetch("/api/faculty/messages", {
      method: "POST",
      body: JSON.stringify({ recipient_user_id: msgStudentId, message: msgText }),
    });
    setMsgText("");
    setStatusMsg("Message sent to student.");
    await loadAll();
  };

  if (!user || !dash) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm font-semibold text-[var(--text-muted)]">
        Loading SCIP Faculty Portal...
      </div>
    );
  }

  const tabs: NavTab[] = [
    { id: "overview", label: "Faculty Overview", icon: <LayoutDashboard className="h-4 w-4" aria-hidden="true" /> },
    { id: "attendance", label: "Live Attendance", icon: <FileCheck2 className="h-4 w-4" aria-hidden="true" /> },
    { id: "students", label: "M2: Student Progress", icon: <Users className="h-4 w-4" aria-hidden="true" /> },
    { id: "assignments", label: "Assignments", icon: <ClipboardList className="h-4 w-4" aria-hidden="true" /> },
    { id: "notices", label: "M2: Comms & Notices", icon: <Bell className="h-4 w-4" aria-hidden="true" /> },
    { id: "timetable", label: "M3: Timetable & Rooms", icon: <CalendarClock className="h-4 w-4" aria-hidden="true" /> },
    { id: "twin", label: "Classroom Activity", icon: <Building2 className="h-4 w-4" aria-hidden="true" /> },
    { id: "assistant", label: "AI Teaching Assistant", icon: <Bot className="h-4 w-4" aria-hidden="true" /> },
  ];

  const handleRealtime = (ev: { type: string; data: Record<string, unknown> }) => {
    if (ev.type === "student.kiosk_checkin") {
      setKioskCheckin(ev.data as typeof kioskCheckin);
    }
    void loadAll();
  };

  return (
    <PortalShell
      portalTitle="SCIP Faculty"
      portalSubtitle={dash.profile.department}
      user={user}
      tabs={tabs}
      activeTab={activeTab}
      onTabChange={setActiveTab}
      onRealtimeEvent={handleRealtime}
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
          {kioskCheckin && (
            <div role="status" className="glass-card border-l-4 border-l-[#8B5CF6] p-5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-extrabold uppercase text-[#6D28D9] dark:text-[#C4B5FD]">
                  Module 2: Shared ESP32 RFID Student ID Check-In
                </p>
                <span className="text-xs text-[var(--text-muted)]">
                  {new Date(kioskCheckin.checked_in_at).toLocaleTimeString()}
                </span>
              </div>
              <p className="text-base font-extrabold">
                {kioskCheckin.student_name} ({kioskCheckin.student_code})
              </p>
              <p className="text-xs text-[var(--text-muted)]">
                Attendance: <span className="font-bold">{kioskCheckin.attendance_percentage}%</span> &bull; CGPA:{" "}
                <span className="font-bold">{kioskCheckin.cgpa}</span> &bull; Pending Assignments:{" "}
                <span className="font-bold">{kioskCheckin.pending_assignments}</span> &bull; Risk:{" "}
                <span className="font-bold uppercase">{kioskCheckin.risk_level}</span>
              </p>
            </div>
          )}
          <div className="glass-card p-6 grid gap-4 md:grid-cols-4">
            <div>
              <p className="text-xs text-[var(--text-muted)]">Faculty Profile</p>
              <p className="text-base font-bold">{dash.profile.full_name}</p>
              <p className="text-xs text-[var(--text-muted)]">{dash.profile.designation} &bull; {dash.profile.employee_code}</p>
            </div>
            <div>
              <p className="text-xs text-[var(--text-muted)]">Assigned Subjects</p>
              <p className="text-2xl font-extrabold">{dash.assigned_subjects.length}</p>
            </div>
            <div>
              <p className="text-xs text-[var(--text-muted)]">Active Sessions</p>
              <p className="text-2xl font-extrabold text-[#10B981]">{dash.active_sessions.length}</p>
            </div>
            <div>
              <p className="text-xs text-[var(--text-muted)]">Shortage Alerts (&lt;75%)</p>
              <p className="text-2xl font-extrabold text-[#EF4444]">{dash.shortage_alerts.length}</p>
            </div>
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            <div className="glass-card p-6 space-y-3">
              <h2 className="text-base font-bold flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
                Assigned Courses & Subjects
              </h2>
              {dash.assigned_subjects.map((s) => (
                <div key={s.id} className="flex items-center justify-between rounded-xl bg-[var(--bg-lavender)]/60 px-4 py-3 text-sm">
                  <div>
                    <span className="font-mono font-bold text-[#6D28D9] dark:text-[#C4B5FD]">{s.code}</span>{" "}
                    <span className="font-semibold">{s.name}</span>
                  </div>
                  <span className="text-xs text-[var(--text-muted)]">{s.credits} cr</span>
                </div>
              ))}
            </div>

            <div className="glass-card p-6 space-y-3">
              <h2 className="text-base font-bold flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-[#EF4444]" aria-hidden="true" />
                Attendance Shortage Alerts
              </h2>
              {dash.shortage_alerts.length === 0 ? (
                <p className="text-sm text-[var(--text-muted)]">No students currently below 75% attendance.</p>
              ) : (
                dash.shortage_alerts.map((al) => (
                  <div key={al.student_id} className="flex items-center justify-between rounded-xl border border-[#EF4444]/30 bg-[#EF4444]/10 px-4 py-3 text-sm">
                    <div>
                      <p className="font-bold">{al.student_name}</p>
                      <p className="text-xs text-[var(--text-muted)]">{al.student_code}</p>
                    </div>
                    <span className="font-bold text-[#EF4444]">{al.attendance_percentage}%</span>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            <div className="glass-card p-6 space-y-3">
              <h2 className="text-base font-bold">Recent Class Attendance</h2>
              {dash.recent_attendance.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No attendance records yet.</p>
              ) : (
                dash.recent_attendance.map((rec) => (
                  <div key={rec.id} className="flex items-center justify-between rounded-xl bg-[var(--bg-lavender)]/55 px-3.5 py-2.5 text-xs">
                    <div>
                      <p className="font-bold">{rec.student_name} ({rec.student_code})</p>
                      <p className="text-[var(--text-muted)]">{rec.subject_code} &bull; {new Date(rec.marked_at).toLocaleString()}</p>
                    </div>
                    <span className={`rounded-lg px-2.5 py-1 font-bold uppercase ${rec.status === "present" ? "bg-[#10B981]/15 text-[#059669]" : "bg-[#EF4444]/15 text-[#EF4444]"}`}>
                      {rec.status}
                    </span>
                  </div>
                ))
              )}
            </div>

            <div className="glass-card p-6 space-y-3">
              <h2 className="text-base font-bold flex items-center gap-2">
                <Bell className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
                Faculty Notifications
              </h2>
              {dash.notifications.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No notifications.</p>
              ) : (
                dash.notifications.map((n) => (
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
        </div>
      )}

      {activeTab === "attendance" && (
        <div className="space-y-5">
          <div className="glass-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-base font-bold">Start Live RFID Attendance Session</h2>
              <a
                href={`${API_BASE}/api/faculty/reports/attendance.pdf`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex min-h-10 items-center gap-1.5 rounded-xl bg-[var(--bg-lavender)] px-3.5 py-2 text-xs font-bold text-[#6D28D9]"
              >
                <Download className="h-4 w-4" aria-hidden="true" /> Export Class PDF
              </a>
            </div>
            <form onSubmit={handleStartSession} className="grid gap-3 md:grid-cols-4">
              <div>
                <label htmlFor="sess-subj" className="mb-1 block text-xs font-semibold">Subject</label>
                <select id="sess-subj" className="scip-input" value={sessSubjectId} onChange={(e) => setSessSubjectId(Number(e.target.value))}>
                  {dash.assigned_subjects.map((s) => (
                    <option key={s.id} value={s.id}>{s.code} - {s.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="sess-room" className="mb-1 block text-xs font-semibold">Classroom</label>
                <select id="sess-room" className="scip-input" value={sessRoomId} onChange={(e) => setSessRoomId(Number(e.target.value))}>
                  {rooms.map((r) => (
                    <option key={r.id} value={r.id}>{r.room_code} - {r.name}</option>
                  ))}
                </select>
              </div>
              <div className="flex items-center gap-2 pt-5">
                <input id="sess-sup" type="checkbox" checked={supervised} onChange={(e) => setSupervised(e.target.checked)} className="h-5 w-5" />
                <label htmlFor="sess-sup" className="text-xs font-semibold">Require Supervised Verification</label>
              </div>
              <div className="flex items-end">
                <button type="submit" className="min-h-12 w-full rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-sm font-bold text-white">
                  Launch Session
                </button>
              </div>
            </form>

            {dash.active_sessions.length > 0 && (
              <div className="space-y-2 pt-3 border-t border-[var(--border-glass)]">
                <p className="text-xs font-bold uppercase text-[#10B981]">Active Classroom Sessions</p>
                {dash.active_sessions.map((s) => (
                  <div key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[#10B981]/10 px-4 py-2.5 text-sm">
                    <span className="flex items-center gap-2 font-semibold">
                      <Radio className="h-4 w-4 text-[#10B981]" aria-hidden="true" />
                      {s.subject_code} in {s.classroom_code}
                      {s.requires_supervised_verification && " (Supervised Check Required)"}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleCloseSession(s.id)}
                      className="rounded-lg bg-[#EF4444]/15 px-3 py-1 text-xs font-bold text-[#EF4444]"
                    >
                      Close Session
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <DataTable
            caption="Class attendance records"
            rowKey={(r) => r.id}
            rows={records}
            columns={[
              { key: "stu", header: "Student", render: (r) => `${r.student_name} (${r.student_code})` },
              { key: "subj", header: "Subject", render: (r) => r.subject_code },
              { key: "status", header: "Status", render: (r) => r.status },
              { key: "ver", header: "Verification", render: (r) => r.verification_status },
              {
                key: "action",
                header: "Supervision",
                render: (r) =>
                  r.verification_status === "pending_supervision" ? (
                    <button
                      type="button"
                      onClick={() => handleVerifySupervision(r.id)}
                      className="rounded-lg bg-[#8B5CF6] px-3 py-1 text-xs font-bold text-white"
                    >
                      Verify Physical Presence
                    </button>
                  ) : (
                    <span className="text-xs text-[var(--text-muted)]">{r.source}</span>
                  ),
              },
            ]}
          />
        </div>
      )}

      {activeTab === "students" && (
        <div className="space-y-4">
          {students.map((s) => (
            <article key={s.id} className="glass-card p-5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold">{s.full_name} ({s.student_code})</h2>
                  <p className="text-xs text-[var(--text-muted)]">{s.email} &bull; CGPA {s.cgpa}</p>
                </div>
                <span
                  className={`rounded-full px-3 py-1 text-xs font-bold uppercase ${
                    s.intelligence.risk_level === "high"
                      ? "bg-[#EF4444]/15 text-[#EF4444]"
                      : s.intelligence.risk_level === "moderate"
                      ? "bg-[#F59E0B]/15 text-[#B45309]"
                      : "bg-[#10B981]/15 text-[#059669]"
                  }`}
                >
                  Risk: {s.intelligence.risk_level}
                </span>
              </div>
              <ul className="list-disc pl-5 text-xs space-y-1 text-[var(--text-muted)]">
                {s.intelligence.explainable_drivers.map((d, i) => (
                  <li key={i}>{d}</li>
                ))}
                {s.intelligence.faculty_interventions.map((inv, i) => (
                  <li key={`inv-${i}`} className="font-semibold text-[#6D28D9] dark:text-[#C4B5FD]">
                    Intervention: {inv}
                  </li>
                ))}
              </ul>
              <p className="text-[11px] italic text-[var(--text-muted)]">{s.intelligence.disclaimer}</p>
            </article>
          ))}
        </div>
      )}

      {activeTab === "assignments" && (
        <div className="space-y-5">
          <form onSubmit={handleCreateAssignment} className="glass-card p-6 space-y-3">
            <h2 className="text-base font-bold">Create Assignment</h2>
            <div className="grid gap-3 md:grid-cols-3">
              <div>
                <label htmlFor="asg-subj" className="mb-1 block text-xs font-semibold">Subject</label>
                <select id="asg-subj" className="scip-input" value={assignForm.subject_id} onChange={(e) => setAssignForm({ ...assignForm, subject_id: Number(e.target.value) })}>
                  {dash.assigned_subjects.map((s) => (
                    <option key={s.id} value={s.id}>{s.code}</option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="asg-title" className="mb-1 block text-xs font-semibold">Title</label>
                <input id="asg-title" required className="scip-input" value={assignForm.title} onChange={(e) => setAssignForm({ ...assignForm, title: e.target.value })} />
              </div>
              <div>
                <label htmlFor="asg-due" className="mb-1 block text-xs font-semibold">Due Date</label>
                <input id="asg-due" type="date" required className="scip-input" value={assignForm.due_date} onChange={(e) => setAssignForm({ ...assignForm, due_date: e.target.value })} />
              </div>
            </div>
            <div>
              <label htmlFor="asg-desc" className="mb-1 block text-xs font-semibold">Instructions</label>
              <textarea id="asg-desc" className="scip-input min-h-20" value={assignForm.description} onChange={(e) => setAssignForm({ ...assignForm, description: e.target.value })} />
            </div>
            <button type="submit" className="min-h-11 rounded-xl bg-[#6D28D9] px-5 text-sm font-bold text-white">
              Publish Assignment
            </button>
          </form>

          <DataTable
            caption="Published assignments"
            rowKey={(r) => r.id}
            rows={assignments}
            columns={[
              { key: "subj", header: "Subject", render: (r) => r.subject_code },
              { key: "title", header: "Assignment", render: (r) => r.title },
              { key: "due", header: "Due Date", render: (r) => new Date(r.due_date).toLocaleDateString() },
              { key: "subs", header: "Submissions", render: (r) => r.submissions_count },
            ]}
          />
        </div>
      )}

      {activeTab === "notices" && (
        <div className="space-y-5">
          <div className="glass-card p-6 space-y-4">
            <h2 className="text-base font-bold">Module 2: Direct Faculty &harr; Student Academic Chat</h2>
            <div className="max-h-60 space-y-2 overflow-y-auto rounded-2xl bg-[var(--bg-secondary)]/70 p-4">
              {!facMessages || facMessages.messages.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No direct student messages yet.</p>
              ) : (
                facMessages.messages.map((m) => (
                  <div key={m.id} className={`rounded-xl p-3 text-xs ${m.is_mine ? "bg-[#8B5CF6]/15 ml-6" : "bg-[var(--bg-glass)] mr-6"}`}>
                    <p className="font-bold">{m.is_mine ? "You" : m.sender_name} &rarr; {m.recipient_name}</p>
                    <p className="mt-0.5">{m.message}</p>
                  </div>
                ))
              )}
            </div>
            <form onSubmit={handleSendStudentMessage} className="grid gap-2 sm:grid-cols-4">
              <select
                aria-label="Select student"
                className="scip-input"
                value={msgStudentId}
                onChange={(e) => setMsgStudentId(Number(e.target.value))}
              >
                {(facMessages?.student_contacts || []).map((sc) => (
                  <option key={sc.user_id} value={sc.user_id}>{sc.full_name} ({sc.student_code})</option>
                ))}
              </select>
              <input
                required
                placeholder="Write feedback or schedule an academic check-in..."
                className="scip-input sm:col-span-2"
                value={msgText}
                onChange={(e) => setMsgText(e.target.value)}
              />
              <button type="submit" className="min-h-12 rounded-xl bg-[#6D28D9] text-sm font-bold text-white">
                Send Reply
              </button>
            </form>
          </div>

          <form onSubmit={handleSendDirectNotif} className="glass-card p-6 space-y-3">
            <h2 className="text-base font-bold">Send Direct Notification (Student / Admin Portal)</h2>
            <div className="grid gap-3 md:grid-cols-3">
              <div className="md:col-span-2">
                <label htmlFor="dn-title" className="mb-1 block text-xs font-semibold">Notification Title</label>
                <input id="dn-title" required className="scip-input" value={directNotif.title} onChange={(e) => setDirectNotif({ ...directNotif, title: e.target.value })} />
              </div>
              <div>
                <label htmlFor="dn-aud" className="mb-1 block text-xs font-semibold">Recipients</label>
                <select id="dn-aud" className="scip-input" value={directNotif.audience} onChange={(e) => setDirectNotif({ ...directNotif, audience: e.target.value })}>
                  <option value="students_and_admins">Students &amp; Admins</option>
                  <option value="students">Students Only</option>
                  <option value="admins">Admins Only</option>
                  <option value="all">All Campus</option>
                </select>
              </div>
            </div>
            <div>
              <label htmlFor="dn-msg" className="mb-1 block text-xs font-semibold">Message</label>
              <textarea id="dn-msg" required className="scip-input min-h-20" value={directNotif.message} onChange={(e) => setDirectNotif({ ...directNotif, message: e.target.value })} />
            </div>
            <button type="submit" className="min-h-11 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-5 text-sm font-bold text-white">
              Send Notification
            </button>
          </form>

          <form onSubmit={handlePostNotice} className="glass-card p-6 space-y-3">
            <h2 className="text-base font-bold">Post Academic Notice</h2>
            <div className="grid gap-3 md:grid-cols-3">
              <div className="md:col-span-2">
                <label htmlFor="nt-title" className="mb-1 block text-xs font-semibold">Notice Title</label>
                <input id="nt-title" required className="scip-input" value={noticeForm.title} onChange={(e) => setNoticeForm({ ...noticeForm, title: e.target.value })} />
              </div>
              <div>
                <label htmlFor="nt-prio" className="mb-1 block text-xs font-semibold">Priority</label>
                <select id="nt-prio" className="scip-input" value={noticeForm.priority} onChange={(e) => setNoticeForm({ ...noticeForm, priority: e.target.value })}>
                  <option value="normal">normal</option>
                  <option value="high">high</option>
                  <option value="urgent">urgent</option>
                </select>
              </div>
            </div>
            <div>
              <label htmlFor="nt-body" className="mb-1 block text-xs font-semibold">Announcement Content</label>
              <textarea id="nt-body" required className="scip-input min-h-24" value={noticeForm.content} onChange={(e) => setNoticeForm({ ...noticeForm, content: e.target.value })} />
            </div>
            <button type="submit" className="min-h-11 rounded-xl bg-[#6D28D9] px-5 text-sm font-bold text-white">
              Broadcast Notice
            </button>
          </form>
          <div className="space-y-3">
            {notices.map((n) => (
              <div key={n.id} className="glass-card p-4">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold">{n.title}</h3>
                  <span className="rounded-lg bg-[var(--bg-lavender)] px-2.5 py-0.5 text-xs font-semibold">{n.priority}</span>
                </div>
                <p className="mt-1 text-sm text-[var(--text-muted)]">{n.content}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === "timetable" && (
        <div className="space-y-5">
          {resourcePlan && (
            <div className="glass-card p-5 space-y-3">
              <h2 className="text-base font-bold">Module 3: PIR &amp; LED Classroom Availability</h2>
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
            caption="Faculty weekly teaching schedule"
            rowKey={(r) => r.id}
            rows={timetable}
            columns={[
              { key: "day", header: "Day", render: (r) => r.day_of_week },
              { key: "time", header: "Time", render: (r) => `${r.start_time} - ${r.end_time}` },
              { key: "subj", header: "Subject", render: (r) => `${r.subject_code} (${r.subject_name})` },
              { key: "room", header: "Classroom", render: (r) => r.classroom_code },
              { key: "type", header: "Type", render: (r) => r.session_type },
            ]}
          />
        </div>
      )}

      {activeTab === "twin" && <DigitalTwinPanel />}

      {activeTab === "assistant" && (
        <div className="glass-card p-6 space-y-4">
          <h2 className="text-base font-bold">AI Teaching & Campus Assistant</h2>
          <div className="max-h-80 space-y-3 overflow-y-auto rounded-2xl bg-[var(--bg-secondary)]/70 p-4">
            {aiChat.length === 0 ? (
              <p className="text-sm text-[var(--text-muted)]">
                Ask about classroom occupancy activity, timetables, library resources, or course notices.
              </p>
            ) : (
              aiChat.map((m, i) => (
                <div key={i} className="space-y-1.5">
                  <p className="text-xs font-bold text-[#6D28D9] dark:text-[#C4B5FD]">You: {m.q}</p>
                  <p className="rounded-xl bg-[var(--bg-glass)] p-3 text-sm">{m.a}</p>
                </div>
              ))
            )}
          </div>
          <form onSubmit={handleAskAssistant} className="flex gap-2">
            <input
              aria-label="Ask AI Teaching Assistant"
              value={aiQuestion}
              onChange={(e) => setAiQuestion(e.target.value)}
              placeholder="Ask about room availability, lab equipment, or timetable..."
              className="scip-input flex-1"
            />
            <button type="submit" className="min-h-12 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-5 text-sm font-bold text-white">
              Ask
            </button>
          </form>
        </div>
      )}
    </PortalShell>
  );
}
