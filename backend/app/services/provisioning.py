from datetime import date, datetime, timedelta, timezone
import secrets
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import generate_device_api_key, hash_api_key, hash_password
from app.models import (
    AcademicMessage,
    AcademicNotice,
    AcademicResult,
    Assignment,
    AttendanceRecord,
    AttendanceSession,
    Badge,
    Classroom,
    Course,
    Department,
    Device,
    EmergencyAlert,
    EnergyRecord,
    Faculty,
    FacultySubjectAssignment,
    LaboratoryAsset,
    LibraryBook,
    LostFoundItem,
    Notification,
    NotificationPreference,
    Permission,
    ProjectTeamPost,
    QueueRecord,
    ResearchResource,
    Role,
    RolePermission,
    Semester,
    SensorEvent,
    Student,
    StudentBadge,
    StudentRfidCard,
    Subject,
    SystemSetting,
    Timetable,
    User,
)
from app.services.attendance_service import compute_attendance_hash
from app.services.audit_service import record_audit_log


DEFAULT_ROLES_PERMS: dict[str, list[str]] = {
    "admin": ["*"],
    "faculty": [
        "faculty.dashboard",
        "faculty.attendance",
        "faculty.assignments",
        "faculty.notices",
        "faculty.reports",
        "campus.view",
    ],
    "student": [
        "student.dashboard",
        "student.attendance",
        "student.library",
        "student.assistant",
        "student.booking",
        "campus.view",
    ],
}


async def ensure_roles_and_permissions(db: AsyncSession) -> dict[str, Role]:
    roles: dict[str, Role] = {}
    all_perm_codes = sorted({p for perms in DEFAULT_ROLES_PERMS.values() for p in perms})
    perm_map: dict[str, Permission] = {}

    for code in all_perm_codes:
        res = await db.execute(select(Permission).where(Permission.code == code))
        perm = res.scalar_one_or_none()
        if not perm:
            perm = Permission(code=code, description=f"Permission {code}")
            db.add(perm)
            await db.flush()
        perm_map[code] = perm

    for role_name, perm_codes in DEFAULT_ROLES_PERMS.items():
        res = await db.execute(select(Role).where(Role.name == role_name))
        role = res.scalar_one_or_none()
        if not role:
            role = Role(name=role_name, description=f"{role_name.capitalize()} role")
            db.add(role)
            await db.flush()
        roles[role_name] = role

        for code in perm_codes:
            perm = perm_map[code]
            existing = await db.execute(
                select(RolePermission).where(
                    RolePermission.role_id == role.id,
                    RolePermission.permission_id == perm.id,
                )
            )
            if not existing.scalar_one_or_none():
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))
    await db.flush()
    return roles


async def provision_admin(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    full_name: str = "SCIP Platform Administrator",
) -> User:
    if not password:
        raise ValueError("Admin password cannot be empty.")
    roles = await ensure_roles_and_permissions(db)
    existing = await db.execute(select(User).where(User.email == email.lower().strip()))
    user = existing.scalar_one_or_none()
    if user:
        raise ValueError(f"User with email {email} already exists.")

    user = User(
        email=email.lower().strip(),
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        role_id=roles["admin"].id,
        is_active=True,
        is_demo_data=False,
    )
    db.add(user)
    await db.flush()
    db.add(NotificationPreference(user_id=user.id))
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="admin.provisioned",
        entity_type="user",
        entity_id=str(user.id),
        details=f"Initial admin provisioned for {user.email}",
    )
    await db.commit()
    return user


async def seed_demo_data(
    db: AsyncSession,
    *,
    faculty_email: str = "dr.elena.vance@scip.demo.edu",
    faculty_password: str | None = None,
    student_email: str = "maya.lin@scip.demo.edu",
    student_password: str | None = None,
) -> dict[str, object]:
    """
    Populates demonstration data for the 4 campus blocks (Sunflower, Mechanical, AS, IB)
    and 1 Digital Library, with realistic attendance, notifications, sensors, and timetable.
    """
    roles = await ensure_roles_and_permissions(db)
    existing_dept = await db.execute(select(Department).where(Department.code == "CSE"))
    if existing_dept.scalar_one_or_none():
        return {"status": "already_seeded"}

    # Departments mapped to the 4 campus blocks
    cse = Department(code="CSE", name="Computer Science & Engineering", building="Sunflower Block")
    mech = Department(code="MECH", name="Mechanical Engineering", building="Mechanical Block")
    as_dept = Department(code="AS", name="Applied Sciences", building="AS Block")
    ib_dept = Department(code="IB", name="Information & Business Systems", building="IB Block")
    db.add_all([cse, mech, as_dept, ib_dept])
    await db.flush()

    # Courses & Semesters
    btech_cs = Course(code="BTECH-CSE", name="B.Tech Computer Science", department_id=cse.id, duration_semesters=8)
    btech_mech = Course(code="BTECH-MECH", name="B.Tech Mechanical Engineering", department_id=mech.id, duration_semesters=8)
    bsc_as = Course(code="BSC-AS", name="B.Sc Applied Sciences", department_id=as_dept.id, duration_semesters=6)
    btech_ib = Course(code="BTECH-IB", name="B.Tech Information Systems", department_id=ib_dept.id, duration_semesters=8)
    db.add_all([btech_cs, btech_mech, bsc_as, btech_ib])

    sem5 = Semester(name="Semester 5 (Fall 2026)", number=5, academic_year="2026-2027", is_current=True)
    sem3 = Semester(name="Semester 3 (Fall 2026)", number=3, academic_year="2026-2027", is_current=False)
    db.add_all([sem5, sem3])
    await db.flush()

    # Subjects across the blocks
    subj_iot = Subject(code="CS301", name="IoT & Embedded Architectures", department_id=cse.id, course_id=btech_cs.id, semester_id=sem5.id, credits=4, weekly_hours=3, is_lab=False)
    subj_db = Subject(code="CS305", name="Distributed Database Systems", department_id=cse.id, course_id=btech_cs.id, semester_id=sem5.id, credits=3, weekly_hours=3, is_lab=False)
    subj_mech = Subject(code="ME302", name="Robotics & CAD Automation", department_id=mech.id, course_id=btech_cs.id, semester_id=sem5.id, credits=3, weekly_hours=2, is_lab=True)
    subj_as = Subject(code="AS304", name="Applied Computational Physics", department_id=as_dept.id, course_id=btech_cs.id, semester_id=sem5.id, credits=3, weekly_hours=2, is_lab=False)
    subj_ib = Subject(code="IB308", name="Smart Enterprise Intelligence", department_id=ib_dept.id, course_id=btech_cs.id, semester_id=sem5.id, credits=3, weekly_hours=2, is_lab=False)
    db.add_all([subj_iot, subj_db, subj_mech, subj_as, subj_ib])
    await db.flush()

    # Classrooms across the 4 Blocks + 1 Digital Library
    now = datetime.now(timezone.utc)
    r_sunflower = Classroom(room_code="SF-101", name="Sunflower Lecture Hall 101", building="Sunflower Block", floor=1, room_type="lecture", capacity=60, is_available=True, map_x=20, map_y=25, current_activity_status="activity_detected", last_activity_at=now)
    r_mech = Classroom(room_code="MECH-201", name="Mechanical Robotics Lab 201", building="Mechanical Block", floor=2, room_type="lab", capacity=40, is_available=True, map_x=78, map_y=25, current_activity_status="activity_detected", last_activity_at=now)
    r_as = Classroom(room_code="AS-102", name="AS Block Seminar Hall 102", building="AS Block", floor=1, room_type="seminar", capacity=50, is_available=True, map_x=20, map_y=72, current_activity_status="idle")
    r_ib = Classroom(room_code="IB-204", name="IB Block Innovation Studio 204", building="IB Block", floor=2, room_type="lecture", capacity=55, is_available=True, map_x=78, map_y=72, current_activity_status="activity_detected", last_activity_at=now)
    r_lib = Classroom(room_code="DLIB-01", name="Central Digital Library", building="Digital Library", floor=1, room_type="library", capacity=200, is_available=True, map_x=49, map_y=48, current_activity_status="activity_detected", last_activity_at=now)
    db.add_all([r_sunflower, r_mech, r_as, r_ib, r_lib])
    await db.flush()

    fac1_pw = faculty_password or secrets.token_urlsafe(12)
    fac2_pw = secrets.token_urlsafe(12)
    stu1_pw = student_password or secrets.token_urlsafe(12)
    stu2_pw = secrets.token_urlsafe(12)
    stu3_pw = secrets.token_urlsafe(12)

    u_fac1 = User(email=faculty_email.lower().strip(), full_name="Dr. Elena Vance", password_hash=hash_password(fac1_pw), role_id=roles["faculty"].id, is_demo_data=True)
    u_fac2 = User(email="prof.arjun.mehta@scip.demo.edu", full_name="Prof. Arjun Mehta", password_hash=hash_password(fac2_pw), role_id=roles["faculty"].id, is_demo_data=True)
    u_stu1 = User(email=student_email.lower().strip(), full_name="Maya Lin", password_hash=hash_password(stu1_pw), role_id=roles["student"].id, is_demo_data=True)
    u_stu2 = User(email="rohan.kapoor@scip.demo.edu", full_name="Rohan Kapoor", password_hash=hash_password(stu2_pw), role_id=roles["student"].id, is_demo_data=True)
    u_stu3 = User(email="sofia.alvarez@scip.demo.edu", full_name="Sofia Alvarez", password_hash=hash_password(stu3_pw), role_id=roles["student"].id, is_demo_data=True)
    db.add_all([u_fac1, u_fac2, u_stu1, u_stu2, u_stu3])
    await db.flush()

    for u in [u_fac1, u_fac2, u_stu1, u_stu2, u_stu3]:
        db.add(NotificationPreference(user_id=u.id))

    f1 = Faculty(user_id=u_fac1.id, employee_code="FAC-1001", department_id=cse.id, designation="Associate Professor", office_room="SF-204", specialization="IoT Security & Edge AI", is_demo_data=True)
    f2 = Faculty(user_id=u_fac2.id, employee_code="FAC-1002", department_id=mech.id, designation="Professor", office_room="MECH-301", specialization="Robotics & Smart Manufacturing", is_demo_data=True)
    db.add_all([f1, f2])
    await db.flush()

    db.add_all([
        FacultySubjectAssignment(faculty_id=f1.id, subject_id=subj_iot.id, semester_id=sem5.id, section="A"),
        FacultySubjectAssignment(faculty_id=f1.id, subject_id=subj_db.id, semester_id=sem5.id, section="A"),
        FacultySubjectAssignment(faculty_id=f1.id, subject_id=subj_ib.id, semester_id=sem5.id, section="A"),
        FacultySubjectAssignment(faculty_id=f2.id, subject_id=subj_mech.id, semester_id=sem5.id, section="A"),
        FacultySubjectAssignment(faculty_id=f2.id, subject_id=subj_as.id, semester_id=sem5.id, section="A"),
    ])

    s1 = Student(user_id=u_stu1.id, student_code="SCIP2025-001", department_id=cse.id, course_id=btech_cs.id, semester_id=sem5.id, batch_year=2025, phone="+1-555-0101", guardian_email="parent.lin@example.edu", parent_notifications_consent=True, reward_points=340, cgpa=9.1, is_demo_data=True)
    s2 = Student(user_id=u_stu2.id, student_code="SCIP2025-002", department_id=mech.id, course_id=btech_cs.id, semester_id=sem5.id, batch_year=2025, phone="+1-555-0102", guardian_email="parent.kapoor@example.edu", parent_notifications_consent=False, reward_points=190, cgpa=7.6, is_demo_data=True)
    s3 = Student(user_id=u_stu3.id, student_code="SCIP2025-003", department_id=ib_dept.id, course_id=btech_cs.id, semester_id=sem5.id, batch_year=2025, phone="+1-555-0103", reward_points=420, cgpa=9.4, is_demo_data=True)
    db.add_all([s1, s2, s3])
    await db.flush()

    # RFID Cards
    c1 = StudentRfidCard(card_uid="A1:B2:C3:D4", student_id=s1.id, status="active", is_demo_data=True)
    c2 = StudentRfidCard(card_uid="E5:F6:11:22", student_id=s2.id, status="active", is_demo_data=True)
    c3 = StudentRfidCard(card_uid="99:88:77:66", student_id=s3.id, status="active", is_demo_data=True)
    db.add_all([c1, c2, c3])

    # ESP32 Devices across the blocks + Digital Library
    dev1_key = generate_device_api_key()
    dev2_key = generate_device_api_key()
    dev1 = Device(device_uid="ESP32-SF101-01", name="Sunflower 101 RFID + PIR Node", device_type="esp32_combo", classroom_id=r_sunflower.id, api_key_hash=hash_api_key(dev1_key), status="online", rfid_reader_status="online", pir_sensor_status="online", firmware_version="scip-esp32-1.0.0", last_heartbeat_at=now, is_demo_data=True)
    dev2 = Device(device_uid="ESP32-MECH201-01", name="Mechanical Lab 201 Node", device_type="esp32_combo", classroom_id=r_mech.id, api_key_hash=hash_api_key(dev2_key), status="online", rfid_reader_status="online", pir_sensor_status="online", firmware_version="scip-esp32-1.0.0", last_heartbeat_at=now, is_demo_data=True)
    dev3 = Device(device_uid="ESP32-AS102-01", name="AS Block 102 PIR Node", device_type="esp32_pir", classroom_id=r_as.id, api_key_hash=hash_api_key(generate_device_api_key()), status="offline", rfid_reader_status="offline", pir_sensor_status="offline", firmware_version="scip-esp32-1.0.0", is_demo_data=True)
    dev4 = Device(device_uid="ESP32-IB204-01", name="IB Block 204 Node", device_type="esp32_combo", classroom_id=r_ib.id, api_key_hash=hash_api_key(generate_device_api_key()), status="online", rfid_reader_status="online", pir_sensor_status="online", firmware_version="scip-esp32-1.0.0", last_heartbeat_at=now, is_demo_data=True)
    dev5 = Device(device_uid="ESP32-DLIB-01", name="Digital Library RFID Kiosk", device_type="esp32_rfid", classroom_id=r_lib.id, api_key_hash=hash_api_key(generate_device_api_key()), status="online", rfid_reader_status="online", pir_sensor_status="online", firmware_version="scip-esp32-1.0.0", last_heartbeat_at=now, is_demo_data=True)
    db.add_all([dev1, dev2, dev3, dev4, dev5])
    await db.flush()

    # Conflict-free Timetable across the 4 blocks
    db.add_all([
        Timetable(subject_id=subj_iot.id, faculty_id=f1.id, classroom_id=r_sunflower.id, semester_id=sem5.id, day_of_week="Mon", start_time="09:00", end_time="10:00", session_type="lecture", is_demo_data=True),
        Timetable(subject_id=subj_db.id, faculty_id=f1.id, classroom_id=r_ib.id, semester_id=sem5.id, day_of_week="Tue", start_time="10:00", end_time="11:00", session_type="lecture", is_demo_data=True),
        Timetable(subject_id=subj_mech.id, faculty_id=f2.id, classroom_id=r_mech.id, semester_id=sem5.id, day_of_week="Wed", start_time="11:00", end_time="13:00", session_type="lab", is_demo_data=True),
        Timetable(subject_id=subj_as.id, faculty_id=f2.id, classroom_id=r_as.id, semester_id=sem5.id, day_of_week="Thu", start_time="09:00", end_time="10:00", session_type="lecture", is_demo_data=True),
        Timetable(subject_id=subj_ib.id, faculty_id=f1.id, classroom_id=r_ib.id, semester_id=sem5.id, day_of_week="Fri", start_time="14:00", end_time="15:00", session_type="lecture", is_demo_data=True),
    ])

    # Attendance Sessions & Historical Records across subjects
    sess_past_1 = AttendanceSession(subject_id=subj_iot.id, faculty_id=f1.id, classroom_id=r_sunflower.id, status="closed", started_at=now - timedelta(days=3), ended_at=now - timedelta(days=3, hours=-1), is_demo_data=True)
    sess_past_2 = AttendanceSession(subject_id=subj_db.id, faculty_id=f1.id, classroom_id=r_ib.id, status="closed", started_at=now - timedelta(days=1), ended_at=now - timedelta(days=1, hours=-1), is_demo_data=True)
    sess_live = AttendanceSession(subject_id=subj_iot.id, faculty_id=f1.id, classroom_id=r_sunflower.id, status="active", started_at=now - timedelta(minutes=25), is_demo_data=True)
    db.add_all([sess_past_1, sess_past_2, sess_live])
    await db.flush()

    h1 = compute_attendance_hash("GENESIS", sess_past_1.id, s1.id, "present", now - timedelta(days=3))
    h2 = compute_attendance_hash(h1, sess_past_1.id, s2.id, "absent", now - timedelta(days=3))
    h3 = compute_attendance_hash(h2, sess_past_2.id, s1.id, "present", now - timedelta(days=1))
    h4 = compute_attendance_hash(h3, sess_past_2.id, s2.id, "present", now - timedelta(days=1))
    h5 = compute_attendance_hash(h4, sess_live.id, s1.id, "present", now - timedelta(minutes=10))
    h6 = compute_attendance_hash(h5, sess_live.id, s3.id, "present", now - timedelta(minutes=8))
    db.add_all([
        AttendanceRecord(session_id=sess_past_1.id, student_id=s1.id, device_id=dev1.id, card_uid=c1.card_uid, status="present", source="rfid", marked_at=now - timedelta(days=3), prev_record_hash="GENESIS", record_hash=h1, is_demo_data=True),
        AttendanceRecord(session_id=sess_past_1.id, student_id=s2.id, device_id=dev1.id, card_uid=c2.card_uid, status="absent", source="manual", marked_at=now - timedelta(days=3), prev_record_hash=h1, record_hash=h2, is_demo_data=True),
        AttendanceRecord(session_id=sess_past_2.id, student_id=s1.id, device_id=dev4.id, card_uid=c1.card_uid, status="present", source="rfid", marked_at=now - timedelta(days=1), prev_record_hash=h2, record_hash=h3, is_demo_data=True),
        AttendanceRecord(session_id=sess_past_2.id, student_id=s2.id, device_id=dev4.id, card_uid=c2.card_uid, status="present", source="rfid", marked_at=now - timedelta(days=1), prev_record_hash=h3, record_hash=h4, is_demo_data=True),
        AttendanceRecord(session_id=sess_live.id, student_id=s1.id, device_id=dev1.id, card_uid=c1.card_uid, status="present", source="rfid", marked_at=now - timedelta(minutes=10), prev_record_hash=h4, record_hash=h5, is_demo_data=True),
        AttendanceRecord(session_id=sess_live.id, student_id=s3.id, device_id=dev1.id, card_uid=c3.card_uid, status="present", source="rfid", marked_at=now - timedelta(minutes=8), prev_record_hash=h5, record_hash=h6, is_demo_data=True),
    ])

    # Academic Results & Assignments
    db.add_all([
        AcademicResult(student_id=s1.id, subject_id=subj_iot.id, semester_id=sem5.id, assessment_name="Midterm 1", score=92, max_score=100, grade="A+", recorded_date=date.today() - timedelta(days=14), is_demo_data=True),
        AcademicResult(student_id=s1.id, subject_id=subj_db.id, semester_id=sem5.id, assessment_name="Quiz 1", score=88, max_score=100, grade="A", recorded_date=date.today() - timedelta(days=7), is_demo_data=True),
        AcademicResult(student_id=s2.id, subject_id=subj_iot.id, semester_id=sem5.id, assessment_name="Midterm 1", score=64, max_score=100, grade="C+", recorded_date=date.today() - timedelta(days=14), is_demo_data=True),
        AcademicResult(student_id=s3.id, subject_id=subj_ib.id, semester_id=sem5.id, assessment_name="Midterm 1", score=96, max_score=100, grade="A+", recorded_date=date.today() - timedelta(days=10), is_demo_data=True),
        Assignment(subject_id=subj_iot.id, faculty_id=f1.id, title="ESP32 SPI & Offline Buffering Design", description="Document the LittleFS ring buffer and retry backoff for RC522 attendance nodes in Sunflower Block.", due_date=now + timedelta(days=5), max_marks=100),
        Assignment(subject_id=subj_db.id, faculty_id=f1.id, title="Distributed Hash-Chained Attendance Ledger", description="Analyze SHA-256 verification across campus blocks.", due_date=now + timedelta(days=8), max_marks=100),
    ])

    # Digital Library & Research
    db.add_all([
        LibraryBook(isbn="978-0134685991", rfid_tag_uid="BK:10:01:AA", title="Designing Data-Intensive Applications", author="Martin Kleppmann", category="Distributed Systems", shelf_location="Digital Library - Stack A-12", total_copies=5, available_copies=4, description="Foundations of reliable, scalable, maintainable systems.", is_demo_data=True),
        LibraryBook(isbn="978-1492032649", rfid_tag_uid="BK:10:02:BB", title="Hands-On Machine Learning", author="Aurelien Geron", category="Artificial Intelligence", shelf_location="Digital Library - Stack B-04", total_copies=6, available_copies=5, description="Scikit-Learn, Keras, and TensorFlow workflows.", is_demo_data=True),
        LibraryBook(isbn="978-1789958034", rfid_tag_uid="BK:10:03:CC", title="ESP32 IoT Engineering Handbook", author="Neil Kolban", category="IoT & Embedded", shelf_location="Digital Library - Stack C-08", total_copies=4, available_copies=3, description="SPI, I2C, Wi-Fi, and MQTT design patterns for ESP32.", is_demo_data=True),
        ResearchResource(title="Low-Power Edge RFID & PIR Fusion for Smart Campuses", authors="Vance et al.", category="IoT & Embedded", tags="esp32,rfid,pir,energy", abstract="Demonstrates 38% HVAC idle energy savings using PIR activity signals.", url="https://arxiv.org/abs/2501.00123", published_year=2025, is_demo_data=True),
        ResearchResource(title="Explainable Student Retention Analytics Using Attendance Trajectories", authors="Mehta & Rao", category="Educational AI", tags="ai,attendance,explainable,learning", abstract="Interpretable gradient features predict attendance shortages 3 weeks early.", url="https://arxiv.org/abs/2502.04412", published_year=2025, is_demo_data=True),
        ResearchResource(title="Distributed Ledger Consensus for Academic Credential & Attendance Verification", authors="Kleppmann & Lin", category="Distributed Systems", tags="distributed,database,sha256,ledger,systems", abstract="Tamper-evident hash-chained records for high-integrity university systems.", url="https://arxiv.org/abs/2503.01980", published_year=2025, is_demo_data=True),
    ])

    # Lab Assets, Sensors, Energy, Badges, Notices, Lost & Found, Queue
    db.add_all([
        LaboratoryAsset(asset_code="LAB-OSC-01", name="Rigol 4-Channel Digital Oscilloscope", classroom_id=r_mech.id, category="Electronics", status="available"),
        LaboratoryAsset(asset_code="LAB-ESP-KIT", name="ESP32 + RC522 + PIR Prototyping Kit", classroom_id=r_mech.id, category="IoT & Embedded", status="available"),
        SensorEvent(device_id=dev1.id, classroom_id=r_sunflower.id, sensor_type="pir_motion", motion_detected=True, activity_label="activity_detected", temperature_c=23.4, light_lux=410.0, is_demo_data=True),
        SensorEvent(device_id=dev2.id, classroom_id=r_mech.id, sensor_type="pir_motion", motion_detected=True, activity_label="activity_detected", temperature_c=22.1, light_lux=520.0, is_demo_data=True),
        SensorEvent(device_id=dev4.id, classroom_id=r_ib.id, sensor_type="pir_motion", motion_detected=True, activity_label="activity_detected", temperature_c=24.0, light_lux=450.0, is_demo_data=True),
        SensorEvent(device_id=dev5.id, classroom_id=r_lib.id, sensor_type="pir_motion", motion_detected=True, activity_label="activity_detected", temperature_c=21.8, light_lux=480.0, is_demo_data=True),
        EnergyRecord(classroom_id=r_sunflower.id, kwh_consumed=14.2, idle_waste_kwh=1.1, hvac_state="active", is_demo_data=True),
        EnergyRecord(classroom_id=r_as.id, kwh_consumed=4.8, idle_waste_kwh=2.9, hvac_state="idle_alert", is_demo_data=True),
        EnergyRecord(classroom_id=r_mech.id, kwh_consumed=19.6, idle_waste_kwh=0.7, hvac_state="eco", is_demo_data=True),
        EnergyRecord(classroom_id=r_ib.id, kwh_consumed=12.4, idle_waste_kwh=0.9, hvac_state="active", is_demo_data=True),
        EnergyRecord(classroom_id=r_lib.id, kwh_consumed=16.5, idle_waste_kwh=0.5, hvac_state="eco", is_demo_data=True),
        AcademicNotice(author_user_id=u_fac1.id, department_id=cse.id, title="Sunflower Block IoT Check-in", content="Bring your registered RFID badge for CS301 check-in in Sunflower Block SF-101.", priority="high"),
        AcademicNotice(author_user_id=u_fac2.id, department_id=mech.id, title="Mechanical Block Lab Safety Orientation", content="Robotics Lab MECH-201 safety briefing begins Wednesday at 11:00.", priority="normal"),
        LostFoundItem(reporter_user_id=u_stu2.id, item_type="found", title="Purple Hydro Flask Bottle", description="Found near Sunflower Block SF-101 podium after morning lecture.", location="Sunflower Block SF-101", tags="bottle,purple,sunflower,101", status="open"),
        QueueRecord(service_point="Library Desk", token_number="LIB-101", user_id=u_stu2.id, status="waiting", estimated_wait_minutes=6),
        ProjectTeamPost(student_id=s1.id, title="Smart Campus Energy Forecasting Team", skills_offered="FastAPI,ESP32,React", skills_needed="PyTorch,Time-Series", description="Building a predictive HVAC optimization model across Sunflower, Mechanical, AS, and IB blocks."),
    ])

    b1 = Badge(code="EARLY_BIRD", name="Punctual Pioneer", description="Consistent on-time RFID check-ins across campus blocks", points=100)
    b2 = Badge(code="LAB_INNOVATOR", name="IoT Builder", description="Completed ESP32 hardware calibration lab", points=150)
    db.add_all([b1, b2])
    await db.flush()
    db.add(StudentBadge(student_id=s1.id, badge_id=b1.id))

    db.add_all([
        Notification(user_id=u_stu1.id, title="Welcome to SCIP", message="Your digital student wallet and RFID card A1:B2:C3:D4 are active across all 4 blocks and the Digital Library.", category="general", is_essential=True),
        Notification(user_id=u_stu1.id, title="CS301 Live Session Active", message="Dr. Elena Vance opened attendance in Sunflower Block SF-101.", category="attendance", is_essential=True),
        Notification(user_id=u_stu2.id, title="Attendance Advisory", message="Your CS301 attendance is currently below 75% in demonstration data.", category="attendance", is_essential=True),
        Notification(user_id=u_fac1.id, title="Attendance Shortage Alert", message="1 student (Rohan Kapoor) is currently below 75% attendance in CS301.", category="attendance", is_essential=True),
        Notification(user_id=u_fac1.id, title="ESP32 Node Offline Notice", message="AS Block 102 PIR Node (ESP32-AS102-01) is currently offline.", category="device", is_essential=False),
    ])
    db.add_all([
        AcademicMessage(sender_user_id=u_fac1.id, recipient_user_id=u_stu1.id, subject_id=subj_iot.id, message="Great progress on your ESP32 SPI architecture draft! Feel free to tap your RFID card at my office kiosk if you want to review lab results."),
        AcademicMessage(sender_user_id=u_stu1.id, recipient_user_id=u_fac1.id, subject_id=subj_iot.id, message="Thank you Dr. Vance! I also borrowed the ESP32 IoT Engineering Handbook from the Digital Library."),
    ])
    db.add(SystemSetting(key="demo_mode_notice", value="Campus layout configured with Sunflower, Mechanical, AS, IB blocks & Digital Library."))

    await db.commit()
    return {
        "status": "seeded",
        "demo_accounts": [
            {"role": "faculty", "email": u_fac1.email, "password": fac1_pw},
            {"role": "faculty", "email": u_fac2.email, "password": fac2_pw},
            {"role": "student", "email": u_stu1.email, "password": stu1_pw},
            {"role": "student", "email": u_stu2.email, "password": stu2_pw},
            {"role": "student", "email": u_stu3.email, "password": stu3_pw},
        ],
        "demo_devices": [
            {"device_uid": dev1.device_uid, "device_key": dev1_key},
            {"device_uid": dev2.device_uid, "device_key": dev2_key},
        ],
    }
