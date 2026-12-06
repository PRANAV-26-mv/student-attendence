from datetime import datetime, timezone
import os
from fpdf import FPDF, XPos, YPos


class ScipReportPDF(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(109, 40, 217)
        self.cell(0, 8, "SCIP - Features & System Working Report | GVN Company", align="L")
        self.set_font("Helvetica", "", 9)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, f"Page {self.page_no()}", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(196, 181, 253)
        self.line(15, 18, 195, 18)
        self.ln(4)

    def footer(self):
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, "Developed by GVN Company | Smart Campus Intelligence Platform (SCIP)", align="C")

    def section_title(self, num: str, title: str):
        self.ln(4)
        self.set_fill_color(237, 233, 254)
        self.set_text_color(49, 46, 129)
        self.set_font("Helvetica", "B", 13)
        self.cell(0, 9, f"  {num}. {title}", fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(2)

    def subheading(self, title: str):
        self.ln(1.5)
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "B", 10.5)
        self.set_text_color(109, 40, 217)
        self.cell(0, 6.5, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def body_para(self, text: str):
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "", 9.6)
        self.set_text_color(30, 27, 75)
        self.multi_cell(0, 5.1, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1.2)

    def bullet(self, lead: str, text: str):
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "", 9.3)
        self.set_text_color(30, 27, 75)
        self.multi_cell(0, 4.9, f"**{lead}:** {text}", markdown=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(0.8)


def build_report(output_path: str):
    pdf = ScipReportPDF()
    pdf.set_margins(15, 18, 15)
    pdf.set_auto_page_break(auto=True, margin=18)

    # Cover Page
    pdf.add_page()
    pdf.set_fill_color(49, 46, 129)
    pdf.rect(0, 0, 210, 72, style="F")

    pdf.set_y(18)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 11, "Smart Campus Intelligence Platform (SCIP)", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(196, 181, 253)
    pdf.cell(0, 8, "One Campus. One Platform. Infinite Possibilities.", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(237, 233, 254)
    pdf.cell(0, 8, "Comprehensive Features & System Working Report", align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_y(85)
    pdf.set_text_color(30, 27, 75)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Developed by: GVN Company", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(
        0,
        6,
        f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | Stack: Next.js + FastAPI + SQLAlchemy + ESP32",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(6)

    pdf.section_title("1", "Platform Overview & Campus Topology")
    pdf.body_para(
        "SCIP connects physical campus infrastructure (ESP32 microcontrollers, RC522 RFID readers, "
        "HC-SR501 PIR motion sensors, SSD1306 OLED displays, and buzzers) with a centralized Python FastAPI "
        "backend, relational database, WebSocket live event hub, and a responsive Next.js glassmorphism web application."
    )
    pdf.subheading("Configured College Blocks & Digital Library")
    pdf.bullet("Sunflower Block (SF-101)", "Computer Science & Engineering lecture hall equipped with ESP32-SF101-01 (RFID + PIR).")
    pdf.bullet("Mechanical Block (MECH-201)", "Robotics & CAD Lab housing laboratory equipment assets and ESP32-MECH201-01.")
    pdf.bullet("AS Block (AS-102)", "Applied Sciences seminar hall monitored by ESP32-AS102-01 PIR activity node.")
    pdf.bullet("IB Block (IB-204)", "Information & Business Systems studio equipped with ESP32-IB204-01.")
    pdf.bullet("Digital Library (DLIB-01)", "Central knowledge commons with RFID book checkout kiosk ESP32-DLIB-01.")

    # Section 2: Auth & Security
    pdf.section_title("2", "Unified Authentication, RBAC & Security Workflow")
    pdf.body_para(
        "All users sign in through a single unified portal (/login -> POST /api/auth/login). The backend "
        "validates credentials, inspects the server-assigned role (admin, faculty, or student), and routes "
        "the user automatically to /admin, /faculty, or /student. Users cannot alter their role from frontend requests."
    )
    pdf.bullet("Argon2id Password Hashing", "Passwords are hashed and verified using argon2-cffi (time_cost=2, memory_cost=65536).")
    pdf.bullet("HTTP-Only Sessions & CSRF", "Login issues an HTTP-only scip_access_token JWT cookie linked to a revocable user_sessions row, paired with a double-submit scip_csrf cookie and X-CSRF-Token header check on mutating requests.")
    pdf.bullet("Optional Two-Factor Auth (2FA)", "TOTP 2FA (/api/auth/2fa/setup, /enable) enforces a 6-digit authenticator code at login when enabled.")
    pdf.bullet("Rate Limiting & Audit", "Sliding-window rate limiting guards login and API routes; all attempts are recorded in login_activities.")
    pdf.bullet("Password Reset", "POST /api/auth/forgot-password generates a 30-minute SHA-256-hashed token delivered via SMTP or dev outbox, verified at /api/auth/reset-password.")

    # Section 3: RFID Attendance & ESP32 Hardware
    pdf.section_title("3", "ESP32 RFID Attendance & Offline Synchronization")
    pdf.body_para(
        "The firmware in hardware/esp32/scip_node.ino integrates an MFRC522 SPI RFID reader, SSD1306 I2C OLED, "
        "active buzzer, PIR motion sensor, and LittleFS storage:"
    )
    pdf.bullet("1. Card Scan & Auth", "RC522 reads the card UID over SPI and sends it to POST /api/iot/rfid/scan with X-Device-ID and X-Device-Key headers.")
    pdf.bullet("2. Validation & Duplicate Guard", "The backend verifies device credentials, confirms the card is active (blocking lost/replaced cards), confirms an active attendance_sessions row exists for the room, and prevents duplicate marks in the same session.")
    pdf.bullet("3. Supervised Verification Policy", "Because an RFID card scan alone is not proof of physical identity, faculty can enable requires_supervised_verification=true on a session, flagging scans as pending_supervision until confirmed.")
    pdf.bullet("4. Tamper-Evident Hash Chain", "Each attendance_records row stores a SHA-256 record_hash chained from prev_record_hash. Post-hoc edits require a mandatory reason and append an immutable audit_logs entry.")
    pdf.bullet("5. Real-Time Feedback & Offline Sync", "The backend broadcasts attendance.recorded over WebSocket (/ws/campus) and updates the student's notifications. The ESP32 displays status on the OLED and sounds buzzer tones. When Wi-Fi is down, scans buffer to LittleFS (/rfid_queue.jsonl) and auto-sync via /api/iot/rfid/sync-batch.")

    # Section 4: Smart Classroom & Digital Twin
    pdf.section_title("4", "PIR Smart Classroom Monitoring & Digital Twin Map")
    pdf.bullet("PIR Motion Activity Only", "ESP32 nodes read HC-SR501 motion pins and post to POST /api/iot/sensors/event. SCIP explicitly labels PIR output as motion/activity detection (activity_detected or idle) rather than exact student headcount.")
    pdf.bullet("Interactive Digital Twin", "GET /api/campus/digital-twin powers an interactive map across Sunflower, Mechanical, AS, IB blocks, and Digital Library with floor filters, live ESP32 node health, and HVAC energy waste metrics.")
    pdf.bullet("Indoor Campus Navigation", "GET /api/campus/navigation computes step-by-step building, skywalk, floor, and corridor walking directions between any two rooms.")
    pdf.bullet("Campus What-If Simulator", "POST /api/campus/simulator/what-if models daily kWh energy savings from PIR-triggered HVAC cutoffs and seat capacity headroom.")

    # Section 5: Portals
    pdf.section_title("5", "Admin, Faculty & Student Portal Capabilities")
    pdf.subheading("Admin Command Portal (/admin)")
    pdf.bullet("Overview & Analytics", "Displays live KPIs, department-wise attendance bar chart (Recharts), recent attendance feed, and campus notifications.")
    pdf.bullet("People & Hardware CRUD", "Create/deactivate students, bulk CSV student import (/api/admin/students/import-csv), manage faculty & subject assignments, register/block/replace RFID cards, and provision ESP32 device keys.")
    pdf.bullet("Governance & PDF Reports", "Export PDF attendance reports (/api/admin/reports/attendance.pdf), verify SHA-256 audit log chain integrity, and trigger JSON database snapshot backups.")

    pdf.subheading("Faculty Teaching Portal (/faculty)")
    pdf.bullet("Live Session Control", "Launch/close RFID attendance sessions, verify supervised attendance, and view shortage alerts (<75%) with explainable AI indicators.")
    pdf.bullet("Assignments & Notices", "Publish assignments, enter academic results, post academic notices (automatically fanning out in-app notifications to students and admins), and query the AI Teaching Assistant.")

    pdf.subheading("Student Intelligence Portal (/student)")
    pdf.bullet("Digital ID Wallet & Attendance", "High-contrast digital student wallet displaying student code, RFID UIDs, overall & subject-wise Recharts attendance, and recent check-ins.")
    pdf.bullet("Smart Digital Library", "Search catalog, borrow/return books with active RFID card validation, and browse AI research paper recommendations.")
    pdf.bullet("Campus Services & Consent", "Book laboratory equipment, join service queues (Library Desk, Registrar, Lab Helpdesk), report/match Lost & Found items by tags, match project teams, earn reward badges, and manage parent notification consent.")

    # Section 6: Timetable, AI & Notifications
    pdf.section_title("6", "Constraint Timetable, Explainable AI & Notifications")
    pdf.bullet("Constraint-Based Timetable Engine", "Checks faculty, classroom, and semester-time collisions before saving (/api/admin/timetables), suggests alternative open slots on HTTP 409 conflicts, and auto-generates conflict-free schedules (/api/admin/timetables/auto-generate/{semester_id}).")
    pdf.bullet("Explainable AI Student Intelligence", "Combines attendance percentage and assessment averages to classify risk (low/moderate/high) with transparent explanatory drivers and an explicit disclaimer that predictions are advisory indicators, not guaranteed outcomes.")
    pdf.bullet("Privacy-Scoped AI Campus Assistant", "Routes queries through backend OpenAI/Gemini API keys (never exposed to frontend) with a deterministic campus knowledge fallback, blocking students from retrieving other students' private records.")
    pdf.bullet("Cross-Portal Notifications", "Faculty notices, direct notifications (/api/campus/notifications/send), and RFID check-ins write persistent notification records read directly on Student, Faculty, and Admin dashboards with live WebSocket updates and Mark Read support.")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    pdf.output(output_path)


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(__file__), "SCIP_Features_Working_Report.pdf")
    build_report(out)
    print(f"Generated: {out} ({os.path.getsize(out)} bytes)")
