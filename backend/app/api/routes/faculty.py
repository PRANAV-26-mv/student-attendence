from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import require_roles
from app.models import (
    AcademicMessage,
    AcademicNotice,
    AcademicResult,
    Assignment,
    AssignmentSubmission,
    AttendanceRecord,
    AttendanceSession,
    Classroom,
    Department,
    Faculty,
    FacultySubjectAssignment,
    Notification,
    Role,
    Student,
    Subject,
    Timetable,
    User,
)
from app.services.realtime import realtime_hub
from app.schemas import (
    AcademicMessageCreate,
    AcademicResultCreate,
    AssignmentCreate,
    AssistantQueryRequest,
    AttendanceCorrectionRequest,
    AttendanceSessionCreate,
    GradeSubmissionRequest,
    NoticeCreate,
)
from app.services.ai_service import ask_campus_assistant, compute_student_intelligence
from app.services.attendance_service import correct_attendance_record
from app.services.pdf_service import generate_attendance_report_pdf
from fastapi.responses import Response

router = APIRouter(
    prefix="/api/faculty",
    tags=["Faculty Portal"],
    dependencies=[Depends(require_roles("faculty", "admin"))],
)


async def _get_faculty_profile(db: AsyncSession, user: User) -> Faculty:
    fac = (await db.execute(select(Faculty).where(Faculty.user_id == user.id))).scalar_one_or_none()
    if not fac:
        raise HTTPException(status_code=403, detail="Faculty profile not linked to this account.")
    return fac


async def _authorized_subject_ids(db: AsyncSession, faculty_id: int) -> set[int]:
    rows = (
        await db.execute(
            select(FacultySubjectAssignment.subject_id).where(
                FacultySubjectAssignment.faculty_id == faculty_id
            )
        )
    ).scalars().all()
    return set(rows)


@router.get("/dashboard")
async def faculty_dashboard(
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    dept = (await db.execute(select(Department).where(Department.id == fac.department_id))).scalar_one_or_none()
    subj_ids = await _authorized_subject_ids(db, fac.id)
    subjects = (
        (await db.execute(select(Subject).where(Subject.id.in_(subj_ids)))).scalars().all()
        if subj_ids
        else []
    )
    active_sessions = (
        await db.execute(
            select(AttendanceSession).where(
                AttendanceSession.faculty_id == fac.id,
                AttendanceSession.status == "active",
            )
        )
    ).scalars().all()
    rooms = {r.id: r for r in (await db.execute(select(Classroom))).scalars().all()}
    subj_map = {s.id: s for s in subjects}

    # Authorized students in faculty's department or assigned course/semester
    course_ids = {s.course_id for s in subjects}
    stu_rows = (
        (
            await db.execute(
                select(Student, User)
                .join(User, Student.user_id == User.id)
                .where(Student.course_id.in_(course_ids))
            )
        ).all()
        if course_ids
        else []
    )

    shortage_alerts = []
    for stu, stu_user in stu_rows:
        intel = await compute_student_intelligence(db, stu.id)
        if intel and intel["attendance_percentage"] < 75.0:
            shortage_alerts.append(
                {
                    "student_id": stu.id,
                    "student_code": stu.student_code,
                    "student_name": stu_user.full_name,
                    "attendance_percentage": intel["attendance_percentage"],
                    "risk_level": intel["risk_level"],
                }
            )

    fac_notifs = (
        await db.execute(
            select(Notification).where(Notification.user_id == user.id).order_by(desc(Notification.created_at)).limit(10)
        )
    ).scalars().all()
    fac_sessions = (
        await db.execute(select(AttendanceSession).where(AttendanceSession.faculty_id == fac.id))
    ).scalars().all()
    fac_sess_ids = [s.id for s in fac_sessions]
    fac_sess_map = {s.id: s for s in fac_sessions}
    recent_att = (
        (
            await db.execute(
                select(AttendanceRecord)
                .where(AttendanceRecord.session_id.in_(fac_sess_ids))
                .order_by(desc(AttendanceRecord.marked_at))
                .limit(8)
            )
        ).scalars().all()
        if fac_sess_ids
        else []
    )
    stu_lookup = {stu.id: (stu, su) for stu, su in stu_rows}

    return {
        "profile": {
            "id": fac.id,
            "employee_code": fac.employee_code,
            "full_name": user.full_name,
            "email": user.email,
            "department": dept.name if dept else "",
            "designation": fac.designation,
            "office_room": fac.office_room,
            "specialization": fac.specialization,
        },
        "assigned_subjects": [
            {"id": s.id, "code": s.code, "name": s.name, "credits": s.credits, "is_lab": s.is_lab}
            for s in subjects
        ],
        "active_sessions": [
            {
                "id": sess.id,
                "subject_code": subj_map[sess.subject_id].code if sess.subject_id in subj_map else "",
                "classroom_code": rooms[sess.classroom_id].room_code if sess.classroom_id in rooms else "",
                "requires_supervised_verification": sess.requires_supervised_verification,
                "started_at": sess.started_at.isoformat(),
            }
            for sess in active_sessions
        ],
        "shortage_alerts": shortage_alerts,
        "authorized_student_count": len(stu_rows),
        "recent_attendance": [
            {
                "id": r.id,
                "student_code": stu_lookup[r.student_id][0].student_code if r.student_id in stu_lookup else "",
                "student_name": stu_lookup[r.student_id][1].full_name if r.student_id in stu_lookup else "",
                "subject_code": subj_map[fac_sess_map[r.session_id].subject_id].code if r.session_id in fac_sess_map and fac_sess_map[r.session_id].subject_id in subj_map else "",
                "status": r.status,
                "marked_at": r.marked_at.isoformat(),
            }
            for r in recent_att
        ],
        "notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "category": n.category,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in fac_notifs
        ],
    }


@router.post("/attendance/sessions")
async def start_attendance_session(
    payload: AttendanceSessionCreate,
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    subj_ids = await _authorized_subject_ids(db, fac.id)
    if payload.subject_id not in subj_ids:
        raise HTTPException(status_code=403, detail="You are not assigned to this subject.")

    sess = AttendanceSession(
        subject_id=payload.subject_id,
        faculty_id=fac.id,
        classroom_id=payload.classroom_id,
        status="active",
        requires_supervised_verification=payload.requires_supervised_verification,
    )
    db.add(sess)
    await db.commit()
    return {"id": sess.id, "status": "active"}


@router.post("/attendance/sessions/{session_id}/close")
async def close_attendance_session(
    session_id: int,
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    sess = (
        await db.execute(
            select(AttendanceSession).where(
                AttendanceSession.id == session_id,
                AttendanceSession.faculty_id == fac.id,
            )
        )
    ).scalar_one_or_none()
    if not sess:
        raise HTTPException(status_code=404, detail="Attendance session not found or unauthorized.")
    sess.status = "closed"
    sess.ended_at = datetime.now(timezone.utc)
    await db.commit()
    return {"id": sess.id, "status": "closed"}


@router.get("/attendance/records")
async def faculty_attendance_records(
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    sessions = (
        await db.execute(select(AttendanceSession).where(AttendanceSession.faculty_id == fac.id))
    ).scalars().all()
    sess_ids = [s.id for s in sessions]
    if not sess_ids:
        return []
    recs = (
        await db.execute(
            select(AttendanceRecord)
            .where(AttendanceRecord.session_id.in_(sess_ids))
            .order_by(desc(AttendanceRecord.marked_at))
        )
    ).scalars().all()
    subjects = {s.id: s for s in (await db.execute(select(Subject))).scalars().all()}
    sess_map = {s.id: s for s in sessions}
    students = {
        s.id: (s, u)
        for s, u in (await db.execute(select(Student, User).join(User, Student.user_id == User.id))).all()
    }
    return [
        {
            "id": r.id,
            "session_id": r.session_id,
            "student_id": r.student_id,
            "student_code": students[r.student_id][0].student_code if r.student_id in students else "",
            "student_name": students[r.student_id][1].full_name if r.student_id in students else "",
            "subject_code": subjects[sess_map[r.session_id].subject_id].code if r.session_id in sess_map else "",
            "status": r.status,
            "verification_status": r.verification_status,
            "source": r.source,
            "marked_at": r.marked_at.isoformat(),
        }
        for r in recs
    ]


@router.post("/attendance/records/{record_id}/verify-supervised")
async def verify_supervised_attendance(
    record_id: int,
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    rec = (await db.execute(select(AttendanceRecord).where(AttendanceRecord.id == record_id))).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found.")
    sess = (
        await db.execute(
            select(AttendanceSession).where(
                AttendanceSession.id == rec.session_id,
                AttendanceSession.faculty_id == fac.id,
            )
        )
    ).scalar_one_or_none()
    if not sess:
        raise HTTPException(status_code=403, detail="Unauthorized to verify this session's attendance.")
    rec.verification_status = "verified_supervised"
    await db.commit()
    return {"id": rec.id, "verification_status": rec.verification_status}


@router.patch("/attendance/records/{record_id}/correct")
async def faculty_correct_attendance(
    record_id: int,
    payload: AttendanceCorrectionRequest,
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    rec = (await db.execute(select(AttendanceRecord).where(AttendanceRecord.id == record_id))).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found.")
    sess = (
        await db.execute(
            select(AttendanceSession).where(
                AttendanceSession.id == rec.session_id,
                AttendanceSession.faculty_id == fac.id,
            )
        )
    ).scalar_one_or_none()
    if not sess:
        raise HTTPException(status_code=403, detail="Unauthorized to modify attendance for unassigned session.")
    updated = await correct_attendance_record(
        db,
        record=rec,
        new_status=payload.status,
        reason=payload.reason,
        actor_user_id=user.id,
    )
    return {"id": updated.id, "status": updated.status, "verification_status": updated.verification_status}


@router.get("/students")
async def faculty_authorized_students(
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    subj_ids = await _authorized_subject_ids(db, fac.id)
    subjects = (
        (await db.execute(select(Subject).where(Subject.id.in_(subj_ids)))).scalars().all()
        if subj_ids
        else []
    )
    course_ids = {s.course_id for s in subjects}
    if not course_ids:
        return []
    rows = (
        await db.execute(
            select(Student, User)
            .join(User, Student.user_id == User.id)
            .where(Student.course_id.in_(course_ids))
        )
    ).all()
    out = []
    for stu, stu_user in rows:
        intel = await compute_student_intelligence(db, stu.id)
        out.append(
            {
                "id": stu.id,
                "student_code": stu.student_code,
                "full_name": stu_user.full_name,
                "email": stu_user.email,
                "cgpa": stu.cgpa,
                "intelligence": intel,
            }
        )
    return out


@router.get("/assignments")
async def list_faculty_assignments(
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    items = (
        await db.execute(select(Assignment).where(Assignment.faculty_id == fac.id).order_by(desc(Assignment.created_at)))
    ).scalars().all()
    subjects = {s.id: s for s in (await db.execute(select(Subject))).scalars().all()}
    subs = (await db.execute(select(AssignmentSubmission))).scalars().all()
    return [
        {
            "id": a.id,
            "subject_id": a.subject_id,
            "subject_code": subjects[a.subject_id].code if a.subject_id in subjects else "",
            "title": a.title,
            "description": a.description,
            "due_date": a.due_date.isoformat(),
            "max_marks": a.max_marks,
            "submissions_count": sum(1 for s in subs if s.assignment_id == a.id),
        }
        for a in items
    ]


@router.post("/assignments")
async def create_assignment(
    payload: AssignmentCreate,
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    subj_ids = await _authorized_subject_ids(db, fac.id)
    if payload.subject_id not in subj_ids:
        raise HTTPException(status_code=403, detail="Unauthorized subject for assignment.")
    item = Assignment(
        subject_id=payload.subject_id,
        faculty_id=fac.id,
        title=payload.title,
        description=payload.description,
        due_date=payload.due_date,
        max_marks=payload.max_marks,
    )
    db.add(item)
    await db.commit()
    return {"id": item.id, "title": item.title}


@router.post("/submissions/{submission_id}/grade")
async def grade_submission(
    submission_id: int,
    payload: GradeSubmissionRequest,
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    sub = (await db.execute(select(AssignmentSubmission).where(AssignmentSubmission.id == submission_id))).scalar_one_or_none()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    assign = (
        await db.execute(
            select(Assignment).where(Assignment.id == sub.assignment_id, Assignment.faculty_id == fac.id)
        )
    ).scalar_one_or_none()
    if not assign:
        raise HTTPException(status_code=403, detail="Unauthorized to grade this submission.")
    sub.marks_awarded = payload.marks_awarded
    sub.feedback = payload.feedback
    sub.status = "graded"
    await db.commit()
    return {"id": sub.id, "status": "graded", "marks_awarded": sub.marks_awarded}


@router.post("/results")
async def record_academic_result(
    payload: AcademicResultCreate,
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    subj_ids = await _authorized_subject_ids(db, fac.id)
    if payload.subject_id not in subj_ids:
        raise HTTPException(status_code=403, detail="Unauthorized subject.")
    res = AcademicResult(**payload.model_dump())
    db.add(res)
    await db.commit()
    return {"id": res.id, "status": "recorded"}


@router.post("/notices")
async def post_academic_notice(
    payload: NoticeCreate,
    user: User = Depends(require_roles("faculty", "admin")),
    db: AsyncSession = Depends(get_db),
):
    notice = AcademicNotice(
        author_user_id=user.id,
        department_id=payload.department_id,
        title=payload.title,
        content=payload.content,
        priority=payload.priority,
    )
    db.add(notice)
    await db.flush()

    # Deliver in-app notifications to target students and admins
    recipient_user_ids: set[int] = set()
    stu_q = select(Student.user_id).join(User, Student.user_id == User.id).where(User.is_active.is_(True))
    if payload.department_id is not None:
        stu_q = stu_q.where(Student.department_id == payload.department_id)
    for uid in (await db.execute(stu_q)).scalars().all():
        recipient_user_ids.add(uid)

    admin_role = (await db.execute(select(Role).where(Role.name == "admin"))).scalar_one_or_none()
    if admin_role:
        admin_uids = (
            await db.execute(select(User.id).where(User.role_id == admin_role.id, User.is_active.is_(True)))
        ).scalars().all()
        for uid in admin_uids:
            recipient_user_ids.add(uid)

    is_essential = payload.priority in ("high", "urgent")
    for uid in recipient_user_ids:
        db.add(
            Notification(
                user_id=uid,
                title=f"[{payload.priority.upper()}] {payload.title}",
                message=f"{payload.content} (From: {user.full_name})",
                category="general",
                is_essential=is_essential,
            )
        )

    await db.commit()
    await realtime_hub.broadcast(
        "notification.created",
        {"title": payload.title, "priority": payload.priority, "recipients": len(recipient_user_ids)},
    )
    return {"id": notice.id, "title": notice.title, "notified_users": len(recipient_user_ids)}


@router.get("/timetable")
async def faculty_timetable(
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    fac = await _get_faculty_profile(db, user)
    rows = (
        await db.execute(
            select(Timetable, Subject, Classroom)
            .join(Subject, Timetable.subject_id == Subject.id)
            .join(Classroom, Timetable.classroom_id == Classroom.id)
            .where(Timetable.faculty_id == fac.id)
        )
    ).all()
    return [
        {
            "id": t.id,
            "day_of_week": t.day_of_week,
            "start_time": t.start_time,
            "end_time": t.end_time,
            "subject_code": s.code,
            "subject_name": s.name,
            "classroom_code": c.room_code,
            "session_type": t.session_type,
        }
        for t, s, c in rows
    ]


@router.post("/ai-assistant")
async def faculty_ai_assistant(
    payload: AssistantQueryRequest,
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    return await ask_campus_assistant(db, user=user, question=payload.question)


@router.get("/reports/attendance.pdf")
async def faculty_attendance_pdf(
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    rows = await faculty_attendance_records(user=user, db=db)
    pdf_bytes = generate_attendance_report_pdf(
        title="Faculty Class Attendance Report",
        generated_by=user.full_name,
        summary_lines=[f"Faculty: {user.full_name}", f"Total Records: {len(rows)}"],
        rows=rows,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="faculty-attendance-report.pdf"'},
    )


@router.get("/messages")
async def faculty_messages(
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    """Module 2: Faculty <-> Student academic communication inbox & authorized student contacts."""
    fac = await _get_faculty_profile(db, user)
    subj_ids = await _authorized_subject_ids(db, fac.id)
    subjects = (
        (await db.execute(select(Subject).where(Subject.id.in_(subj_ids)))).scalars().all()
        if subj_ids
        else []
    )
    subj_map = {s.id: s for s in subjects}
    course_ids = {s.course_id for s in subjects}
    stu_rows = (
        (
            await db.execute(
                select(Student, User)
                .join(User, Student.user_id == User.id)
                .where(Student.course_id.in_(course_ids))
            )
        ).all()
        if course_ids
        else []
    )

    msgs = (
        await db.execute(
            select(AcademicMessage)
            .where(
                (AcademicMessage.sender_user_id == user.id)
                | (AcademicMessage.recipient_user_id == user.id)
            )
            .order_by(AcademicMessage.created_at.asc())
        )
    ).scalars().all()
    users_map = {u.id: u for u in (await db.execute(select(User))).scalars().all()}

    return {
        "student_contacts": [
            {"user_id": su.id, "full_name": su.full_name, "student_code": s.student_code, "email": su.email}
            for s, su in stu_rows
        ],
        "messages": [
            {
                "id": m.id,
                "sender_user_id": m.sender_user_id,
                "sender_name": users_map[m.sender_user_id].full_name if m.sender_user_id in users_map else "",
                "recipient_user_id": m.recipient_user_id,
                "recipient_name": users_map[m.recipient_user_id].full_name if m.recipient_user_id in users_map else "",
                "subject_code": subj_map[m.subject_id].code if m.subject_id in subj_map else None,
                "message": m.message,
                "is_mine": m.sender_user_id == user.id,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


@router.post("/messages")
async def faculty_send_message(
    payload: AcademicMessageCreate,
    user: User = Depends(require_roles("faculty")),
    db: AsyncSession = Depends(get_db),
):
    await _get_faculty_profile(db, user)
    recipient = (await db.execute(select(User).where(User.id == payload.recipient_user_id))).scalar_one_or_none()
    if not recipient or not recipient.is_active:
        raise HTTPException(status_code=404, detail="Student recipient not found.")

    msg = AcademicMessage(
        sender_user_id=user.id,
        recipient_user_id=recipient.id,
        subject_id=payload.subject_id,
        message=payload.message.strip(),
    )
    db.add(msg)
    db.add(
        Notification(
            user_id=recipient.id,
            title=f"Faculty Message from {user.full_name}",
            message=payload.message.strip()[:160],
            category="general",
            is_essential=False,
        )
    )
    await db.commit()
    await realtime_hub.broadcast(
        "communication.message",
        {"sender_user_id": user.id, "recipient_user_id": recipient.id, "sender_name": user.full_name},
    )
    return {"id": msg.id, "status": "sent"}
