from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    totp_code: str | None = Field(default=None, max_length=10)


class InitialSetupRequest(BaseModel):
    admin_email: EmailStr
    admin_password: str = Field(min_length=4, max_length=128)
    admin_name: str = Field(default="Campus Administrator", min_length=2, max_length=150)
    seed_campus_blocks: bool = True
    faculty_email: EmailStr | None = None
    faculty_password: str | None = Field(default=None, min_length=4, max_length=128)
    student_email: EmailStr | None = None
    student_password: str | None = Field(default=None, min_length=4, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class Enable2FARequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class StudentCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    student_code: str | None = Field(default=None, max_length=32)
    department_id: int
    course_id: int
    semester_id: int
    batch_year: int = Field(default=2025, ge=2000, le=2040)
    phone: str = Field(default="", max_length=32)
    guardian_email: EmailStr | None = None
    parent_notifications_consent: bool = False
    rfid_card_uid: str | None = Field(default=None, max_length=64)


class StudentUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    department_id: int | None = None
    course_id: int | None = None
    semester_id: int | None = None
    phone: str | None = None
    guardian_email: EmailStr | None = None
    parent_notifications_consent: bool | None = None
    is_active: bool | None = None
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)


class FacultyCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    employee_code: str | None = Field(default=None, max_length=32)
    department_id: int
    designation: str = Field(default="Assistant Professor", max_length=100)
    office_room: str = Field(default="", max_length=64)
    specialization: str = Field(default="", max_length=200)


class FacultyAssignSubject(BaseModel):
    faculty_id: int
    subject_id: int
    semester_id: int
    section: str = Field(default="A", max_length=16)


class RfidRegisterRequest(BaseModel):
    card_uid: str = Field(min_length=4, max_length=64)
    student_id: int


class RfidBlockRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=255)


class RfidReplaceRequest(BaseModel):
    new_card_uid: str = Field(min_length=4, max_length=64)
    reason: str = Field(default="Lost/damaged replacement", max_length=255)


class DeviceRegisterRequest(BaseModel):
    device_uid: str = Field(min_length=3, max_length=64)
    name: str = Field(min_length=2, max_length=120)
    device_type: Literal["esp32_combo", "esp32_rfid", "esp32_pir", "esp32_library_kiosk", "esp32_shared_kiosk"] = "esp32_combo"
    classroom_id: int | None = None


class ClassroomCreate(BaseModel):
    room_code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    building: str = Field(min_length=2, max_length=100)
    floor: int = Field(default=1, ge=0, le=30)
    room_type: Literal["lecture", "lab", "library", "seminar"] = "lecture"
    capacity: int = Field(default=60, ge=1, le=1000)
    is_available: bool = True
    map_x: float = 50.0
    map_y: float = 50.0


class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=16)
    name: str = Field(min_length=2, max_length=150)
    building: str = Field(default="Main Academic Block", max_length=100)


class CourseCreate(BaseModel):
    code: str = Field(min_length=2, max_length=24)
    name: str = Field(min_length=2, max_length=160)
    department_id: int
    duration_semesters: int = Field(default=8, ge=1, le=12)


class SubjectCreate(BaseModel):
    code: str = Field(min_length=2, max_length=24)
    name: str = Field(min_length=2, max_length=160)
    department_id: int
    course_id: int
    semester_id: int
    credits: int = Field(default=3, ge=1, le=10)
    weekly_hours: int = Field(default=3, ge=1, le=12)
    is_lab: bool = False


class AttendanceSessionCreate(BaseModel):
    subject_id: int
    classroom_id: int
    requires_supervised_verification: bool = False


class AttendanceCorrectionRequest(BaseModel):
    status: Literal["present", "late", "absent", "excused"]
    reason: str = Field(min_length=4, max_length=255)


class AssignmentCreate(BaseModel):
    subject_id: int
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=4000)
    due_date: datetime
    max_marks: float = Field(default=100.0, gt=0)


class AssignmentSubmitRequest(BaseModel):
    submission_text: str = Field(min_length=5, max_length=8000)


class GradeSubmissionRequest(BaseModel):
    marks_awarded: float = Field(ge=0)
    feedback: str = Field(default="", max_length=2000)


class AcademicResultCreate(BaseModel):
    student_id: int
    subject_id: int
    semester_id: int
    assessment_name: str = Field(min_length=2, max_length=80)
    score: float = Field(ge=0)
    max_score: float = Field(default=100.0, gt=0)
    grade: str = Field(default="A", max_length=8)


class NoticeCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    content: str = Field(min_length=3, max_length=4000)
    department_id: int | None = None
    priority: Literal["normal", "high", "urgent"] = "normal"


class TimetableCreate(BaseModel):
    subject_id: int
    faculty_id: int
    classroom_id: int
    semester_id: int
    day_of_week: Literal["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    session_type: Literal["lecture", "lab", "seminar"] = "lecture"


class LibraryBookCreate(BaseModel):
    isbn: str = Field(min_length=4, max_length=32)
    rfid_tag_uid: str | None = Field(default=None, max_length=64)
    title: str = Field(min_length=2, max_length=220)
    author: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=80)
    shelf_location: str = Field(default="Digital Library", max_length=64)
    total_copies: int = Field(default=1, ge=1, le=500)
    description: str = ""


class LibraryBorrowRequest(BaseModel):
    book_id: int
    card_uid: str | None = None


class LibraryKioskScanPayload(BaseModel):
    tag_uid: str = Field(min_length=4, max_length=64)
    borrower_card_uid: str | None = Field(default=None, max_length=64)
    action: Literal["auto", "borrow", "return"] = "auto"


class SharedRfidTapPayload(BaseModel):
    uid: str = Field(min_length=4, max_length=64)
    mode: Literal["auto", "library", "attendance", "progress"] = "auto"
    borrower_card_uid: str | None = Field(default=None, max_length=64)
    scanned_at: datetime | None = None
    offline_buffered: bool = False


class AcademicMessageCreate(BaseModel):
    recipient_user_id: int
    subject_id: int | None = None
    message: str = Field(min_length=1, max_length=2000)


class RfidScanPayload(BaseModel):
    card_uid: str = Field(min_length=4, max_length=64)
    scanned_at: datetime | None = None
    offline_buffered: bool = False
    verification_pin: str | None = None


class RfidBatchSyncPayload(BaseModel):
    scans: list[RfidScanPayload] = Field(min_length=1, max_length=100)


class DeviceHeartbeatPayload(BaseModel):
    rfid_status: str = "online"
    pir_status: str = "online"
    rssi: int | None = None
    uptime_seconds: int | None = None
    firmware_version: str | None = None


class SensorEventPayload(BaseModel):
    sensor_type: Literal["pir_motion", "temperature", "light"] = "pir_motion"
    motion_detected: bool | None = None
    activity_label: str = "activity_detected"
    temperature_c: float | None = None
    light_lux: float | None = None


class AssistantQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


class LabBookingCreate(BaseModel):
    asset_id: int
    start_time: datetime
    end_time: datetime
    purpose: str = Field(min_length=3, max_length=255)


class QueueJoinRequest(BaseModel):
    service_point: Literal["Library Desk", "Registrar", "Lab Helpdesk", "Academic Advising"]


class EmergencyAlertCreate(BaseModel):
    title: str = Field(min_length=3, max_length=180)
    severity: Literal["info", "warning", "critical"] = "high"
    location: str = Field(default="All Campus", max_length=120)
    instructions: str = Field(min_length=5, max_length=2000)


class LostFoundCreate(BaseModel):
    item_type: Literal["lost", "found"]
    title: str = Field(min_length=2, max_length=160)
    description: str = Field(min_length=4, max_length=2000)
    location: str = Field(min_length=2, max_length=120)
    tags: str = Field(default="", max_length=255)
    image_signature: str = Field(default="", max_length=128)


class ProjectTeamCreate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    skills_offered: str = Field(min_length=2, max_length=255)
    skills_needed: str = Field(min_length=2, max_length=255)
    description: str = Field(default="", max_length=2000)


class NotificationPrefUpdate(BaseModel):
    email_enabled: bool
    attendance_alerts: bool
    timetable_changes: bool
    assignment_reminders: bool
    library_due_alerts: bool


class NotificationSendRequest(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    message: str = Field(min_length=2, max_length=2000)
    category: Literal["general", "attendance", "timetable", "assignment", "library", "device", "emergency"] = "general"
    audience: Literal["all", "students", "faculty", "admins", "students_and_admins"] = "all"
    is_essential: bool = True


class WhatIfSimRequest(BaseModel):
    target_utilization_pct: float = Field(default=80.0, ge=10.0, le=100.0)
    eco_hvac_enabled: bool = True
    pir_auto_cutoff: bool = True
