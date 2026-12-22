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
  BookOpen,
  Building2,
  CalendarClock,
  CheckCircle2,
  Cpu,
  CreditCard,
  Download,
  FileCheck2,
  LayoutDashboard,
  Plus,
  Settings,
  ShieldAlert,
  Users,
} from "lucide-react";
import { API_BASE, ApiError, apiFetch, CurrentUser } from "@/lib/api";
import { PortalShell, NavTab } from "@/components/layout/PortalShell";
import { DataTable } from "@/components/ui/DataTable";
import { ModalDialog } from "@/components/ui/ModalDialog";
import { DigitalTwinPanel } from "@/components/campus/DigitalTwinPanel";

interface AdminOverview {
  kpis: {
    total_students: number;
    total_faculty: number;
    present_records: number;
    absent_records: number;
    attendance_percentage: number;
    active_classrooms: number;
    online_esp32_devices: number;
    total_esp32_devices: number;
    library_resources: number;
    pending_notifications: number;
  };
  department_analytics: { department: string; attendance_pct: number; students: number }[];
  recent_attendance: {
    id: number;
    student_code: string;
    student_name: string;
    subject_code: string;
    status: string;
    source: string;
    marked_at: string;
  }[];
  recent_notifications: {
    id: number;
    title: string;
    message: string;
    category: string;
    is_read: boolean;
    created_at: string;
  }[];
  contains_demo_data: boolean;
}

interface StudentRow {
  id: number;
  student_code: string;
  full_name: string;
  email: string;
  is_active: boolean;
  department_code: string;
  course_code: string;
  rfid_card_uid: string | null;
  cgpa: number;
}

interface FacultyRow {
  id: number;
  employee_code: string;
  full_name: string;
  email: string;
  department_code: string;
  designation: string;
  office_room: string;
}

interface RfidCardRow {
  id: number;
  card_uid: string;
  student_id: number;
  student_code: string;
  student_name: string;
  status: string;
  blocked_reason: string | null;
}

interface DeviceRow {
  id: number;
  device_uid: string;
  name: string;
  device_type: string;
  classroom_code: string | null;
  status: string;
  rfid_reader_status: string;
  pir_sensor_status: string;
  last_heartbeat_at: string | null;
}

interface AttendanceRow {
  id: number;
  student_code: string;
  student_name: string;
  subject_code: string;
  status: string;
  verification_status: string;
  source: string;
  marked_at: string;
  record_hash: string;
}

interface CatalogData {
  departments: { id: number; code: string; name: string; building: string }[];
  courses: { id: number; code: string; name: string; department_id: number }[];
  semesters: { id: number; name: string; is_current: boolean }[];
  subjects: { id: number; code: string; name: string }[];
  classrooms: { id: number; room_code: string; name: string; building: string; capacity: number; current_activity_status: string }[];
}

export default function AdminPortalPage() {
  const router = useRouter();
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [students, setStudents] = useState<StudentRow[]>([]);
  const [faculty, setFaculty] = useState<FacultyRow[]>([]);
  const [cards, setCards] = useState<RfidCardRow[]>([]);
  const [devices, setDevices] = useState<DeviceRow[]>([]);
  const [attendance, setAttendance] = useState<AttendanceRow[]>([]);
  const [catalog, setCatalog] = useState<CatalogData | null>(null);
  const [auditInfo, setAuditInfo] = useState<{
    chain_integrity: { valid: boolean; checked_entries: number };
    logs: { id: number; action: string; entity_type: string; details: string; entry_hash: string; created_at: string }[];
  } | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  // Modals
  const [studentModal, setStudentModal] = useState(false);
  const [deviceModal, setDeviceModal] = useState(false);
  const [newDeviceSecret, setNewDeviceSecret] = useState<string | null>(null);
  const [correctModal, setCorrectModal] = useState<AttendanceRow | null>(null);
  const [corrStatus, setCorrStatus] = useState("present");
  const [corrReason, setCorrReason] = useState("");

  // Student form state
  const [stuForm, setStuForm] = useState({
    full_name: "",
    email: "",
    password: "",
    department_id: 1,
    course_id: 1,
    semester_id: 1,
    rfid_card_uid: "",
  });

  // Device form state
  const [devForm, setDevForm] = useState({
    device_uid: "",
    name: "",
    device_type: "esp32_combo",
    classroom_id: 1,
  });

  // Notification compose state
  const [notifForm, setNotifForm] = useState({ title: "", message: "", audience: "all", category: "general" });

  // Module 1: Digital Library admin state
  const [libAdmin, setLibAdmin] = useState<{
    analytics: { total_titles: number; total_copies: number; available_copies: number; active_loans: number; overdue_loans: number; rfid_kiosk_scans: number };
    books: { id: number; isbn: string; rfid_tag_uid: string | null; title: string; author: string; category: string; shelf_location: string; total_copies: number; available_copies: number }[];
    transactions: { id: number; book_title: string; student_code: string; student_name: string; status: string; due_at: string }[];
  } | null>(null);
  const [bookForm, setBookForm] = useState({ isbn: "", rfid_tag_uid: "", title: "", author: "", category: "IoT & Embedded", shelf_location: "Digital Library - Stack A", total_copies: 3 });

  // Module 3: Resource Planning & Timetable state
  const [timetables, setTimetables] = useState<{
    id: number; day_of_week: string; start_time: string; end_time: string; session_type: string; subject_code: string; subject_name: string; classroom_code: string; building: string; faculty_name: string;
  }[]>([]);
  const [resourcePlan, setResourcePlan] = useState<{
    measurement_policy: string;
    rooms: { id: number; room_code: string; name: string; building: string; pir_activity: string; led_state: string; scheduled_slots_count: number; idle_waste_kwh: number }[];
  } | null>(null);
  const [slotForm, setSlotForm] = useState({ subject_id: 1, faculty_id: 1, classroom_id: 1, semester_id: 1, day_of_week: "Thu", start_time: "10:00", end_time: "11:00", session_type: "lecture" });
  const [slotConflict, setSlotConflict] = useState<{ conflicts: string[]; alternative_suggestions: { day_of_week: string; start_time: string; end_time: string }[] } | null>(null);

  const handleSendNotification = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch<{ recipients: number }>("/api/campus/notifications/send", {
      method: "POST",
      body: JSON.stringify(notifForm),
    });
    setNotifForm({ title: "", message: "", audience: "all", category: "general" });
    setStatusMsg(`Notification delivered to ${res.recipients} user(s).`);
    await loadAll();
  };

  // What-if simulator state
  const [simResult, setSimResult] = useState<{
    projected_daily_kwh: number;
    estimated_energy_savings_pct: number;
    recommendation: string;
  } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const me = await apiFetch<CurrentUser>("/api/auth/me");
      if (me.role !== "admin") {
        router.push(`/${me.role}`);
        return;
      }
      setUser(me);
      const [ov, st, fa, rf, dv, att, cat, au, lb, tts, rp] = await Promise.all([
        apiFetch<AdminOverview>("/api/admin/overview"),
        apiFetch<StudentRow[]>("/api/admin/students"),
        apiFetch<FacultyRow[]>("/api/admin/faculty"),
        apiFetch<RfidCardRow[]>("/api/admin/rfid/cards"),
        apiFetch<DeviceRow[]>("/api/admin/devices"),
        apiFetch<AttendanceRow[]>("/api/admin/attendance"),
        apiFetch<CatalogData>("/api/admin/academics/catalog"),
        apiFetch<{
          chain_integrity: { valid: boolean; checked_entries: number };
          logs: { id: number; action: string; entity_type: string; details: string; entry_hash: string; created_at: string }[];
        }>("/api/admin/system/audit-logs"),
        apiFetch<typeof libAdmin>("/api/admin/library"),
        apiFetch<typeof timetables>("/api/admin/timetables"),
        apiFetch<typeof resourcePlan>("/api/campus/resource-planning"),
      ]);
      setOverview(ov);
      setStudents(st);
      setFaculty(fa);
      setCards(rf);
      setDevices(dv);
      setAttendance(att);
      setCatalog(cat);
      setAuditInfo(au);
      setLibAdmin(lb);
      setTimetables(tts);
      setResourcePlan(rp);
      if (cat.subjects[0] && fa[0] && cat.classrooms[0] && cat.semesters[0]) {
        setSlotForm((sf) => ({
          ...sf,
          subject_id: cat.subjects[0].id,
          faculty_id: fa[0].id,
          classroom_id: cat.classrooms[0].id,
          semester_id: cat.semesters.find((s) => s.is_current)?.id || cat.semesters[0].id,
        }));
      }
      if (cat.departments[0]) {
        setStuForm((f) => ({
          ...f,
          department_id: cat.departments[0].id,
          course_id: cat.courses[0]?.id || 1,
          semester_id: cat.semesters[0]?.id || 1,
        }));
      }
      if (cat.classrooms[0]) {
        setDevForm((f) => ({ ...f, classroom_id: cat.classrooms[0].id }));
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

  const handleCreateStudent = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/admin/students", {
      method: "POST",
      body: JSON.stringify({
        ...stuForm,
        rfid_card_uid: stuForm.rfid_card_uid || undefined,
      }),
    });
    setStudentModal(false);
    setStuForm({ ...stuForm, full_name: "", email: "", password: "", rfid_card_uid: "" });
    setStatusMsg("Student created and provisioned successfully.");
    await loadAll();
  };

  const handleToggleStudentActive = async (row: StudentRow) => {
    await apiFetch(`/api/admin/students/${row.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !row.is_active }),
    });
    setStatusMsg(`Student ${row.student_code} ${row.is_active ? "deactivated" : "activated"}.`);
    await loadAll();
  };

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    const res = await apiFetch<{ created: number; skipped: number }>("/api/admin/students/import-csv", {
      method: "POST",
      body: fd,
    });
    setStatusMsg(`CSV import complete: ${res.created} created, ${res.skipped} skipped.`);
    await loadAll();
  };

  const handleBlockCard = async (card: RfidCardRow) => {
    await apiFetch(`/api/admin/rfid/cards/${card.id}/block`, {
      method: "POST",
      body: JSON.stringify({ reason: "Blocked by administrator via portal" }),
    });
    setStatusMsg(`Card ${card.card_uid} blocked.`);
    await loadAll();
  };

  const handleRegisterDevice = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiFetch<{ device_uid: string; device_api_key: string }>("/api/admin/devices", {
      method: "POST",
      body: JSON.stringify(devForm),
    });
    setNewDeviceSecret(`Device ${res.device_uid} Key (save now): ${res.device_api_key}`);
    await loadAll();
  };

  const handleCorrectAttendance = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!correctModal) return;
    await apiFetch(`/api/admin/attendance/${correctModal.id}/correct`, {
      method: "PATCH",
      body: JSON.stringify({ status: corrStatus, reason: corrReason }),
    });
    setCorrectModal(null);
    setCorrReason("");
    setStatusMsg("Attendance record corrected with audit trail entry.");
    await loadAll();
  };

  const handleAutoTimetable = async () => {
    const semId = catalog?.semesters.find((s) => s.is_current)?.id || catalog?.semesters[0]?.id || 1;
    const res = await apiFetch<{ message: string }>(`/api/admin/timetables/auto-generate/${semId}`, {
      method: "POST",
    });
    setStatusMsg(res.message);
    await loadAll();
  };

  const handleScheduleSlot = async (e: React.FormEvent) => {
    e.preventDefault();
    setSlotConflict(null);
    try {
      await apiFetch("/api/admin/timetables", {
        method: "POST",
        body: JSON.stringify(slotForm),
      });
      setStatusMsg("Timetable slot scheduled with zero conflicts.");
      await loadAll();
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && typeof err.detail === "object" && err.detail !== null) {
        setSlotConflict(err.detail as typeof slotConflict);
      } else {
        setStatusMsg(err instanceof Error ? err.message : "Failed to schedule slot.");
      }
    }
  };

  const handleDeleteSlot = async (slotId: number) => {
    await apiFetch(`/api/admin/timetables/${slotId}`, { method: "DELETE" });
    setStatusMsg("Timetable slot removed.");
    await loadAll();
  };

  const handleAddBook = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/admin/library/books", {
      method: "POST",
      body: JSON.stringify({ ...bookForm, rfid_tag_uid: bookForm.rfid_tag_uid || undefined }),
    });
    setBookForm({ isbn: "", rfid_tag_uid: "", title: "", author: "", category: "IoT & Embedded", shelf_location: "Digital Library - Stack A", total_copies: 3 });
    setStatusMsg("RFID-tagged book added to Digital Library.");
    await loadAll();
  };

  const handleBackup = async () => {
    const res = await apiFetch<{ file: string }>("/api/admin/system/backup", { method: "POST" });
    setStatusMsg(`Database snapshot backup saved to ${res.file}`);
    await loadAll();
  };

  const handleRunSimulator = async () => {
    const res = await apiFetch<{
      projected_daily_kwh: number;
      estimated_energy_savings_pct: number;
      recommendation: string;
    }>("/api/campus/simulator/what-if", {
      method: "POST",
      body: JSON.stringify({ target_utilization_pct: 82, eco_hvac_enabled: true, pir_auto_cutoff: true }),
    });
    setSimResult(res);
  };

  const handleMarkNotifRead = async (notifId: number) => {
    await apiFetch(`/api/campus/notifications/${notifId}/read`, { method: "POST" });
    await loadAll();
  };

  if (!user || !overview) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm font-semibold text-[var(--text-muted)]">
        Loading SCIP Admin Command Portal...
      </div>
    );
  }

  const tabs: NavTab[] = [
    { id: "overview", label: "Dashboard Overview", icon: <LayoutDashboard className="h-4 w-4" aria-hidden="true" /> },
    { id: "students", label: "Student Management", icon: <Users className="h-4 w-4" aria-hidden="true" /> },
    { id: "faculty", label: "Faculty Management", icon: <Users className="h-4 w-4" aria-hidden="true" /> },
    { id: "rfid", label: "RFID Cards & Scans", icon: <CreditCard className="h-4 w-4" aria-hidden="true" /> },
    { id: "attendance", label: "Attendance & PDF", icon: <FileCheck2 className="h-4 w-4" aria-hidden="true" /> },
    { id: "devices", label: "ESP32 Hardware", icon: <Cpu className="h-4 w-4" aria-hidden="true" /> },
    { id: "library", label: "M1: Digital Library", icon: <BookOpen className="h-4 w-4" aria-hidden="true" /> },
    { id: "academics", label: "M3: Resource & Timetable", icon: <CalendarClock className="h-4 w-4" aria-hidden="true" /> },
    { id: "twin", label: "Digital Twin Campus", icon: <Building2 className="h-4 w-4" aria-hidden="true" /> },
    { id: "system", label: "Audits, Backups & 2FA", icon: <Settings className="h-4 w-4" aria-hidden="true" /> },
  ];

  return (
    <PortalShell
      portalTitle="SCIP Admin"
      portalSubtitle="Command & Governance"
      user={user}
      tabs={tabs}
      activeTab={activeTab}
      onTabChange={setActiveTab}
      onRealtimeEvent={() => loadAll()}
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
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Total Students", val: overview.kpis.total_students },
              { label: "Total Faculty", val: overview.kpis.total_faculty },
              { label: "Attendance Rate", val: `${overview.kpis.attendance_percentage}%` },
              { label: "Online ESP32 Nodes", val: `${overview.kpis.online_esp32_devices}/${overview.kpis.total_esp32_devices}` },
              { label: "Active Classrooms (PIR)", val: overview.kpis.active_classrooms },
              { label: "Present Records", val: overview.kpis.present_records },
              { label: "Library Books", val: overview.kpis.library_resources },
              { label: "Unread Notifications", val: overview.kpis.pending_notifications },
            ].map((kpi) => (
              <div key={kpi.label} className="glass-card p-5">
                <p className="text-xs font-semibold text-[var(--text-muted)]">{kpi.label}</p>
                <p className="mt-2 text-2xl font-extrabold">{kpi.val}</p>
              </div>
            ))}
          </div>

          <div className="glass-card p-6">
            <h2 className="mb-4 text-base font-bold">Department-Wise Attendance Analytics (%)</h2>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={overview.department_analytics}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(139,92,246,0.2)" />
                  <XAxis dataKey="department" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Bar dataKey="attendance_pct" fill="#8B5CF6" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <div className="glass-card p-6 space-y-3">
              <h2 className="text-base font-bold">Recent Attendance Feed</h2>
              {overview.recent_attendance.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No attendance records recorded yet.</p>
              ) : (
                overview.recent_attendance.map((rec) => (
                  <div key={rec.id} className="flex items-center justify-between rounded-xl bg-[var(--bg-lavender)]/55 px-3.5 py-2.5 text-xs">
                    <div>
                      <p className="font-bold">{rec.student_name} ({rec.student_code})</p>
                      <p className="text-[var(--text-muted)]">{rec.subject_code} &bull; {rec.source} &bull; {new Date(rec.marked_at).toLocaleString()}</p>
                    </div>
                    <span className={`rounded-lg px-2.5 py-1 font-bold uppercase ${rec.status === "present" ? "bg-[#10B981]/15 text-[#059669]" : "bg-[#EF4444]/15 text-[#EF4444]"}`}>
                      {rec.status}
                    </span>
                  </div>
                ))
              )}
            </div>

            <div className="glass-card p-6 space-y-3">
              <h2 className="text-base font-bold">Campus Notifications ({overview.kpis.pending_notifications} unread)</h2>
              <form onSubmit={handleSendNotification} className="space-y-2 rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-secondary)]/70 p-3">
                <p className="text-xs font-bold text-[#6D28D9] dark:text-[#C4B5FD]">Send Notification</p>
                <div className="grid gap-2 sm:grid-cols-2">
                  <input
                    required
                    placeholder="Notification title"
                    className="scip-input min-h-10 text-xs"
                    value={notifForm.title}
                    onChange={(e) => setNotifForm({ ...notifForm, title: e.target.value })}
                  />
                  <select
                    aria-label="Target audience"
                    className="scip-input min-h-10 text-xs"
                    value={notifForm.audience}
                    onChange={(e) => setNotifForm({ ...notifForm, audience: e.target.value })}
                  >
                    <option value="all">All (Students, Faculty, Admins)</option>
                    <option value="students">Students Only</option>
                    <option value="faculty">Faculty Only</option>
                    <option value="students_and_admins">Students &amp; Admins</option>
                  </select>
                </div>
                <div className="flex gap-2">
                  <input
                    required
                    placeholder="Notification message..."
                    className="scip-input min-h-10 flex-1 text-xs"
                    value={notifForm.message}
                    onChange={(e) => setNotifForm({ ...notifForm, message: e.target.value })}
                  />
                  <button type="submit" className="rounded-xl bg-[#6D28D9] px-4 text-xs font-bold text-white">
                    Send
                  </button>
                </div>
              </form>
              {overview.recent_notifications.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No notifications available.</p>
              ) : (
                overview.recent_notifications.map((n) => (
                  <div key={n.id} className="flex items-start justify-between gap-3 rounded-xl bg-[var(--bg-lavender)]/55 px-3.5 py-2.5 text-xs">
                    <div>
                      <p className="font-bold">{n.title}</p>
                      <p className="text-[var(--text-muted)]">{n.message}</p>
                    </div>
                    {!n.is_read ? (
                      <button
                        type="button"
                        onClick={() => handleMarkNotifRead(n.id)}
                        className="shrink-0 rounded-lg bg-[#8B5CF6] px-2.5 py-1 font-bold text-white"
                      >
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

      {activeTab === "students" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => setStudentModal(true)}
              className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-4 py-2 text-sm font-bold text-white"
            >
              <Plus className="h-4 w-4" aria-hidden="true" /> Add Student
            </button>
            <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-[var(--border-glass)] bg-[var(--bg-glass)] px-4 py-2 text-sm font-semibold">
              Import CSV
              <input type="file" accept=".csv" onChange={handleCsvUpload} className="sr-only" />
            </label>
          </div>
          <DataTable
            caption="Registered students"
            rowKey={(r) => r.id}
            rows={students}
            columns={[
              { key: "code", header: "Student ID", render: (r) => <span className="font-mono font-semibold">{r.student_code}</span> },
              { key: "name", header: "Name", render: (r) => r.full_name },
              { key: "dept", header: "Dept / Course", render: (r) => `${r.department_code} • ${r.course_code}` },
              { key: "rfid", header: "RFID UID", render: (r) => <span className="font-mono text-xs">{r.rfid_card_uid || "Unassigned"}</span> },
              {
                key: "status",
                header: "Status",
                render: (r) => (
                  <button
                    type="button"
                    onClick={() => handleToggleStudentActive(r)}
                    className={`rounded-lg px-2.5 py-1 text-xs font-bold ${
                      r.is_active ? "bg-[#10B981]/15 text-[#059669]" : "bg-[#EF4444]/15 text-[#EF4444]"
                    }`}
                  >
                    {r.is_active ? "Active" : "Deactivated"}
                  </button>
                ),
              },
            ]}
          />
        </div>
      )}

      {activeTab === "faculty" && (
        <DataTable
          caption="Campus faculty directory"
          rowKey={(r) => r.id}
          rows={faculty}
          columns={[
            { key: "code", header: "Employee Code", render: (r) => <span className="font-mono font-semibold">{r.employee_code}</span> },
            { key: "name", header: "Name", render: (r) => r.full_name },
            { key: "email", header: "Email", render: (r) => r.email },
            { key: "dept", header: "Department", render: (r) => r.department_code },
            { key: "desig", header: "Designation", render: (r) => `${r.designation} (${r.office_room})` },
          ]}
        />
      )}

      {activeTab === "rfid" && (
        <DataTable
          caption="Student RFID card registry"
          rowKey={(r) => r.id}
          rows={cards}
          columns={[
            { key: "uid", header: "Card UID", render: (r) => <span className="font-mono font-bold">{r.card_uid}</span> },
            { key: "student", header: "Student", render: (r) => `${r.student_name} (${r.student_code})` },
            { key: "status", header: "Card Status", render: (r) => r.status },
            {
              key: "action",
              header: "Security Action",
              render: (r) =>
                r.status === "active" ? (
                  <button
                    type="button"
                    onClick={() => handleBlockCard(r)}
                    className="rounded-lg bg-[#EF4444]/15 px-3 py-1 text-xs font-bold text-[#EF4444]"
                  >
                    Block Lost Card
                  </button>
                ) : (
                  <span className="text-xs text-[var(--text-muted)]">{r.blocked_reason || "Inactive"}</span>
                ),
            },
          ]}
        />
      )}

      {activeTab === "attendance" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3">
            <a
              href={`${API_BASE}/api/admin/reports/attendance.pdf`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-[#6D28D9] px-4 py-2 text-sm font-bold text-white"
            >
              <Download className="h-4 w-4" aria-hidden="true" /> Export PDF Report
            </a>
          </div>
          <DataTable
            caption="Campus attendance audit log"
            rowKey={(r) => r.id}
            rows={attendance}
            columns={[
              { key: "student", header: "Student", render: (r) => `${r.student_name} (${r.student_code})` },
              { key: "subj", header: "Subject", render: (r) => r.subject_code },
              { key: "status", header: "Status", render: (r) => r.status },
              { key: "ver", header: "Verification", render: (r) => r.verification_status },
              { key: "hash", header: "Chain Hash", render: (r) => <span className="font-mono text-xs">{r.record_hash}</span> },
              {
                key: "edit",
                header: "Audit Correction",
                render: (r) => (
                  <button
                    type="button"
                    onClick={() => {
                      setCorrectModal(r);
                      setCorrStatus(r.status);
                    }}
                    className="rounded-lg bg-[var(--bg-lavender)] px-3 py-1 text-xs font-bold text-[#6D28D9]"
                  >
                    Correct
                  </button>
                ),
              },
            ]}
          />
        </div>
      )}

      {activeTab === "devices" && (
        <div className="space-y-4">
          <button
            type="button"
            onClick={() => {
              setNewDeviceSecret(null);
              setDeviceModal(true);
            }}
            className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-4 py-2 text-sm font-bold text-white"
          >
            <Plus className="h-4 w-4" aria-hidden="true" /> Register ESP32 Device
          </button>
          <DataTable
            caption="Registered ESP32 hardware nodes"
            rowKey={(r) => r.id}
            rows={devices}
            columns={[
              { key: "uid", header: "Device UID", render: (r) => <span className="font-mono font-bold">{r.device_uid}</span> },
              { key: "name", header: "Node Name", render: (r) => r.name },
              { key: "room", header: "Classroom", render: (r) => r.classroom_code || "Unassigned" },
              { key: "status", header: "Status", render: (r) => r.status },
              { key: "sensors", header: "RFID / PIR", render: (r) => `${r.rfid_reader_status} / ${r.pir_sensor_status}` },
            ]}
          />
        </div>
      )}

      {activeTab === "library" && libAdmin && (
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-4">
            {[
              { label: "Total Titles", val: libAdmin.analytics.total_titles },
              { label: "Available Copies", val: `${libAdmin.analytics.available_copies}/${libAdmin.analytics.total_copies}` },
              { label: "Active Loans", val: libAdmin.analytics.active_loans },
              { label: "RFID Kiosk Scans", val: libAdmin.analytics.rfid_kiosk_scans },
            ].map((k) => (
              <div key={k.label} className="glass-card p-4">
                <p className="text-xs text-[var(--text-muted)]">{k.label}</p>
                <p className="mt-1 text-xl font-extrabold">{k.val}</p>
              </div>
            ))}
          </div>

          <form onSubmit={handleAddBook} className="glass-card p-6 space-y-3">
            <h2 className="text-base font-bold">Module 1: Register Book &amp; RFID Tag</h2>
            <div className="grid gap-3 md:grid-cols-3">
              <input required placeholder="Book Title" className="scip-input" value={bookForm.title} onChange={(e) => setBookForm({ ...bookForm, title: e.target.value })} />
              <input required placeholder="Author" className="scip-input" value={bookForm.author} onChange={(e) => setBookForm({ ...bookForm, author: e.target.value })} />
              <input required placeholder="ISBN" className="scip-input" value={bookForm.isbn} onChange={(e) => setBookForm({ ...bookForm, isbn: e.target.value })} />
              <input placeholder="RFID Tag UID (e.g. BK:10:04:DD)" className="scip-input" value={bookForm.rfid_tag_uid} onChange={(e) => setBookForm({ ...bookForm, rfid_tag_uid: e.target.value })} />
              <input required placeholder="Category" className="scip-input" value={bookForm.category} onChange={(e) => setBookForm({ ...bookForm, category: e.target.value })} />
              <button type="submit" className="min-h-12 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-sm font-bold text-white">
                Add RFID Book
              </button>
            </div>
          </form>

          <DataTable
            caption="Digital Library RFID inventory"
            rowKey={(r) => r.id}
            rows={libAdmin.books}
            columns={[
              { key: "title", header: "Book", render: (r) => `${r.title} — ${r.author}` },
              { key: "tag", header: "RFID Tag UID", render: (r) => <span className="font-mono text-xs font-bold">{r.rfid_tag_uid || "Unassigned"}</span> },
              { key: "cat", header: "Category", render: (r) => r.category },
              { key: "avail", header: "Copies", render: (r) => `${r.available_copies}/${r.total_copies}` },
            ]}
          />
        </div>
      )}

      {activeTab === "academics" && (
        <div className="space-y-5">
          {resourcePlan && (
            <div className="glass-card p-6 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold">Module 3: PIR Motion &amp; LED Room Resource Monitor</h2>
                  <p className="text-xs text-[var(--text-muted)]">{resourcePlan.measurement_policy}</p>
                </div>
              </div>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                {resourcePlan.rooms.map((rm) => (
                  <div key={rm.id} className="rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-secondary)]/65 p-3.5 text-xs space-y-1">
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
                    <p className="font-semibold">{rm.building}</p>
                    <p className="text-[var(--text-muted)]">LED: {rm.led_state.replace("_", " ")} &bull; Slots: {rm.scheduled_slots_count}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="glass-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="text-base font-bold">Constraint-Based Timetable Scheduler</h2>
                <p className="text-xs text-[var(--text-muted)]">
                  Detects faculty, room, and time collisions automatically and suggests conflict-free alternatives.
                </p>
              </div>
              <button
                type="button"
                onClick={handleAutoTimetable}
                className="min-h-11 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-5 py-2 text-sm font-bold text-white"
              >
                Auto-Generate Conflict-Free Timetable
              </button>
            </div>

            {catalog && (
              <form onSubmit={handleScheduleSlot} className="grid gap-2 sm:grid-cols-3 lg:grid-cols-6 pt-2 border-t border-[var(--border-glass)]">
                <select aria-label="Subject" className="scip-input text-xs" value={slotForm.subject_id} onChange={(e) => setSlotForm({ ...slotForm, subject_id: Number(e.target.value) })}>
                  {catalog.subjects.map((s) => <option key={s.id} value={s.id}>{s.code}</option>)}
                </select>
                <select aria-label="Faculty" className="scip-input text-xs" value={slotForm.faculty_id} onChange={(e) => setSlotForm({ ...slotForm, faculty_id: Number(e.target.value) })}>
                  {faculty.map((f) => <option key={f.id} value={f.id}>{f.full_name}</option>)}
                </select>
                <select aria-label="Classroom" className="scip-input text-xs" value={slotForm.classroom_id} onChange={(e) => setSlotForm({ ...slotForm, classroom_id: Number(e.target.value) })}>
                  {catalog.classrooms.map((r) => <option key={r.id} value={r.id}>{r.room_code}</option>)}
                </select>
                <select aria-label="Day" className="scip-input text-xs" value={slotForm.day_of_week} onChange={(e) => setSlotForm({ ...slotForm, day_of_week: e.target.value })}>
                  {["Mon", "Tue", "Wed", "Thu", "Fri"].map((d) => <option key={d} value={d}>{d}</option>)}
                </select>
                <input aria-label="Start time" className="scip-input text-xs" value={slotForm.start_time} onChange={(e) => setSlotForm({ ...slotForm, start_time: e.target.value })} />
                <button type="submit" className="min-h-12 rounded-xl bg-[#6D28D9] text-xs font-bold text-white">
                  Schedule Slot
                </button>
              </form>
            )}

            {slotConflict && (
              <div role="alert" className="rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-3 text-xs space-y-1">
                <p className="font-bold text-[#B91C1C] dark:text-[#FCA5A5]">
                  Conflict Detected: {slotConflict.conflicts.join(" ")}
                </p>
                <p>
                  Suggested open slots:{" "}
                  {slotConflict.alternative_suggestions.map((a) => `${a.day_of_week} ${a.start_time}-${a.end_time}`).join(" | ")}
                </p>
              </div>
            )}
          </div>

          <DataTable
            caption="Scheduled campus timetable slots"
            rowKey={(r) => r.id}
            rows={timetables}
            columns={[
              { key: "day", header: "Day", render: (r) => r.day_of_week },
              { key: "time", header: "Time", render: (r) => `${r.start_time} - ${r.end_time}` },
              { key: "subj", header: "Subject", render: (r) => `${r.subject_code} (${r.subject_name})` },
              { key: "room", header: "Room", render: (r) => `${r.classroom_code} (${r.building})` },
              { key: "fac", header: "Faculty", render: (r) => r.faculty_name },
              {
                key: "del",
                header: "Remove",
                render: (r) => (
                  <button type="button" onClick={() => handleDeleteSlot(r.id)} className="rounded-lg bg-[#EF4444]/15 px-2.5 py-1 text-xs font-bold text-[#EF4444]">
                    Delete
                  </button>
                ),
              },
            ]}
          />
        </div>
      )}

      {activeTab === "twin" && <DigitalTwinPanel />}

      {activeTab === "system" && (
        <div className="space-y-5">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="glass-card p-6 space-y-3">
              <h2 className="text-base font-bold flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
                Tamper-Evident Audit Chain
              </h2>
              <p className="text-sm">
                Status:{" "}
                <span className="font-bold text-[#10B981]">
                  {auditInfo?.chain_integrity.valid ? "VERIFIED INTACT" : "TAMPER DETECTED"}
                </span>{" "}
                ({auditInfo?.chain_integrity.checked_entries || 0} chained entries)
              </p>
              <button
                type="button"
                onClick={handleBackup}
                className="min-h-11 rounded-xl bg-[#312E81] px-4 py-2 text-sm font-bold text-white"
              >
                Run Database Snapshot Backup
              </button>
            </div>

            <div className="glass-card p-6 space-y-3">
              <h2 className="text-base font-bold flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
                Campus What-If Simulator
              </h2>
              <p className="text-xs text-[var(--text-muted)]">
                Model energy savings from PIR-linked HVAC cutoff & 82% utilization targets.
              </p>
              <button
                type="button"
                onClick={handleRunSimulator}
                className="min-h-11 rounded-xl bg-[#8B5CF6] px-4 py-2 text-sm font-bold text-white"
              >
                Run Energy & Capacity Simulation
              </button>
              {simResult && (
                <div className="rounded-xl bg-[var(--bg-lavender)]/70 p-3 text-xs space-y-1">
                  <p className="font-bold">
                    Projected Savings: {simResult.estimated_energy_savings_pct}% ({simResult.projected_daily_kwh} kWh/day)
                  </p>
                  <p>{simResult.recommendation}</p>
                </div>
              )}
            </div>
          </div>

          <DataTable
            caption="Immutable system audit logs"
            rowKey={(r) => r.id}
            rows={auditInfo?.logs || []}
            columns={[
              { key: "action", header: "Action", render: (r) => <span className="font-mono text-xs font-bold">{r.action}</span> },
              { key: "entity", header: "Entity", render: (r) => r.entity_type },
              { key: "details", header: "Details", render: (r) => r.details },
              { key: "hash", header: "SHA-256", render: (r) => <span className="font-mono text-xs">{r.entry_hash}</span> },
            ]}
          />
        </div>
      )}

      {/* Add Student Modal */}
      <ModalDialog open={studentModal} onClose={() => setStudentModal(false)} title="Add New Student">
        <form onSubmit={handleCreateStudent} className="space-y-3">
          <div>
            <label htmlFor="stu-name" className="mb-1 block text-xs font-semibold">Full Name</label>
            <input id="stu-name" required className="scip-input" value={stuForm.full_name} onChange={(e) => setStuForm({ ...stuForm, full_name: e.target.value })} />
          </div>
          <div>
            <label htmlFor="stu-email" className="mb-1 block text-xs font-semibold">Email</label>
            <input id="stu-email" type="email" required className="scip-input" value={stuForm.email} onChange={(e) => setStuForm({ ...stuForm, email: e.target.value })} />
          </div>
          <div>
            <label htmlFor="stu-pw" className="mb-1 block text-xs font-semibold">Initial Password (8+ chars)</label>
            <input id="stu-pw" type="password" minLength={8} required className="scip-input" value={stuForm.password} onChange={(e) => setStuForm({ ...stuForm, password: e.target.value })} />
          </div>
          <div>
            <label htmlFor="stu-rfid" className="mb-1 block text-xs font-semibold">RFID Card UID (optional)</label>
            <input id="stu-rfid" placeholder="e.g. B2:C3:D4:E5" className="scip-input" value={stuForm.rfid_card_uid} onChange={(e) => setStuForm({ ...stuForm, rfid_card_uid: e.target.value })} />
          </div>
          <button type="submit" className="min-h-11 w-full rounded-xl bg-[#6D28D9] text-sm font-bold text-white">
            Provision Student Account
          </button>
        </form>
      </ModalDialog>

      {/* Register Device Modal */}
      <ModalDialog open={deviceModal} onClose={() => setDeviceModal(false)} title="Register ESP32 Hardware Node">
        <form onSubmit={handleRegisterDevice} className="space-y-3">
          <div>
            <label htmlFor="dev-uid" className="mb-1 block text-xs font-semibold">Device UID</label>
            <input id="dev-uid" placeholder="ESP32-TB103-01" required className="scip-input" value={devForm.device_uid} onChange={(e) => setDevForm({ ...devForm, device_uid: e.target.value })} />
          </div>
          <div>
            <label htmlFor="dev-name" className="mb-1 block text-xs font-semibold">Node Name</label>
            <input id="dev-name" required className="scip-input" value={devForm.name} onChange={(e) => setDevForm({ ...devForm, name: e.target.value })} />
          </div>
          {newDeviceSecret && (
            <div role="status" className="rounded-xl bg-[#10B981]/15 p-3 font-mono text-xs break-all">
              {newDeviceSecret}
            </div>
          )}
          <button type="submit" className="min-h-11 w-full rounded-xl bg-[#6D28D9] text-sm font-bold text-white">
            Generate Provisioned API Key
          </button>
        </form>
      </ModalDialog>

      {/* Attendance Correction Modal */}
      <ModalDialog open={Boolean(correctModal)} onClose={() => setCorrectModal(null)} title="Correct Attendance (Audit Trail)">
        <form onSubmit={handleCorrectAttendance} className="space-y-3">
          <div>
            <label htmlFor="corr-status" className="mb-1 block text-xs font-semibold">Updated Status</label>
            <select id="corr-status" className="scip-input" value={corrStatus} onChange={(e) => setCorrStatus(e.target.value)}>
              <option value="present">present</option>
              <option value="late">late</option>
              <option value="excused">excused</option>
              <option value="absent">absent</option>
            </select>
          </div>
          <div>
            <label htmlFor="corr-reason" className="mb-1 block text-xs font-semibold">Mandatory Audit Reason</label>
            <textarea id="corr-reason" required minLength={4} className="scip-input min-h-24" value={corrReason} onChange={(e) => setCorrReason(e.target.value)} />
          </div>
          <button type="submit" className="min-h-11 w-full rounded-xl bg-[#6D28D9] text-sm font-bold text-white">
            Save Audited Correction
          </button>
        </form>
      </ModalDialog>
    </PortalShell>
  );
}
