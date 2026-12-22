from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models import (
    AcademicMessage,
    AcademicResult,
    Assignment,
    AssignmentSubmission,
    AttendanceRecord,
    AttendanceSession,
    Badge,
    Classroom,
    Course,
    Department,
    Faculty,
    FacultySubjectAssignment,
    LibraryBook,
    LibraryTransaction,
    Notification,
    NotificationPreference,
    ProjectTeamPost,
    ResearchResource,
    Semester,
    Student,
    StudentBadge,
    StudentRfidCard,
    Subject,
    Timetable,
    User,
)
from app.schemas import (
    AcademicMessageCreate,
    AssignmentSubmitRequest,
    AssistantQueryRequest,
    LibraryBorrowRequest,
    NotificationPrefUpdate,
    ProjectTeamCreate,
)
from app.services.ai_service import ask_campus_assistant, compute_student_intelligence
from app.services.library_service import (
    get_library_analytics,
    get_personalized_research_recommendations,
)
from app.services.realtime import realtime_hub

router = APIRouter(
    prefix="/api/student",
    tags=["Student Portal"],
    dependencies=[Depends(require_roles("student"))],
)


async def _get_student_profile(db: AsyncSession, user: User) -> Student:
    stu = (await db.execute(select(Student).where(Student.user_id == user.id))).scalar_one_or_none()
    if not stu:
        raise HTTPException(status_code=403, detail="Student profile not linked.")
    return stu


@router.get("/dashboard")
async def student_dashboard(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    dept = (await db.execute(select(Department).where(Department.id == stu.department_id))).scalar_one_or_none()
    course = (await db.execute(select(Course).where(Course.id == stu.course_id))).scalar_one_or_none()
    sem = (await db.execute(select(Semester).where(Semester.id == stu.semester_id))).scalar_one_or_none()
    cards = (await db.execute(select(StudentRfidCard).where(StudentRfidCard.student_id == stu.id))).scalars().all()
    intel = await compute_student_intelligence(db, stu.id)
    all_notifs = (
        await db.execute(
            select(Notification).where(Notification.user_id == user.id).order_by(desc(Notification.created_at)).limit(10)
        )
    ).scalars().all()
    unread_notifs = [n for n in all_notifs if not n.is_read]
    recent_att = (
        await db.execute(
            select(AttendanceRecord)
            .where(AttendanceRecord.student_id == stu.id)
            .order_by(desc(AttendanceRecord.marked_at))
            .limit(6)
        )
    ).scalars().all()
    sessions_map = {s.id: s for s in (await db.execute(select(AttendanceSession))).scalars().all()}
    subjects_map = {s.id: s for s in (await db.execute(select(Subject))).scalars().all()}
    badges = (
        await db.execute(
            select(StudentBadge, Badge)
            .join(Badge, StudentBadge.badge_id == Badge.id)
            .where(StudentBadge.student_id == stu.id)
        )
    ).all()

    return {
        "profile": {
            "id": stu.id,
            "student_code": stu.student_code,
            "full_name": user.full_name,
            "email": user.email,
            "department": dept.name if dept else "",
            "department_code": dept.code if dept else "",
            "course": course.name if course else "",
            "semester": sem.name if sem else "",
            "batch_year": stu.batch_year,
            "cgpa": stu.cgpa,
            "reward_points": stu.reward_points,
            "parent_notifications_consent": stu.parent_notifications_consent,
            "is_demo_data": stu.is_demo_data,
        },
        "digital_identity": {
            "wallet_id": f"SCIP-ID-{stu.student_code}",
            "rfid_cards": [
                {"id": c.id, "card_uid": c.card_uid, "status": c.status, "issued_at": c.issued_at.isoformat()}
                for c in cards
            ],
        },
        "intelligence": intel,
        "unread_notifications_count": len(unread_notifs),
        "recent_notifications": [
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "category": n.category,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in all_notifs
        ],
        "recent_attendance": [
            {
                "id": r.id,
                "subject_code": subjects_map[sessions_map[r.session_id].subject_id].code if r.session_id in sessions_map and sessions_map[r.session_id].subject_id in subjects_map else "GEN",
                "status": r.status,
                "source": r.source,
                "marked_at": r.marked_at.isoformat(),
            }
            for r in recent_att
        ],
        "badges": [
            {"code": b.code, "name": b.name, "description": b.description, "points": b.points}
            for _, b in badges
        ],
    }


@router.get("/attendance")
async def student_attendance(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    recs = (
        await db.execute(
            select(AttendanceRecord)
            .where(AttendanceRecord.student_id == stu.id)
            .order_by(desc(AttendanceRecord.marked_at))
        )
    ).scalars().all()
    sessions = {s.id: s for s in (await db.execute(select(AttendanceSession))).scalars().all()}
    subjects = {s.id: s for s in (await db.execute(select(Subject))).scalars().all()}

    subj_summary: dict[str, dict[str, int | str]] = {}
    records_list = []
    for r in recs:
        sess = sessions.get(r.session_id)
        subj = subjects.get(sess.subject_id) if sess else None
        code = subj.code if subj else "GEN"
        name = subj.name if subj else "General"
        if code not in subj_summary:
            subj_summary[code] = {"subject_code": code, "subject_name": name, "present": 0, "total": 0}
        subj_summary[code]["total"] = int(subj_summary[code]["total"]) + 1
        if r.status in ("present", "late", "excused"):
            subj_summary[code]["present"] = int(subj_summary[code]["present"]) + 1
        records_list.append(
            {
                "id": r.id,
                "subject_code": code,
                "subject_name": name,
                "status": r.status,
                "verification_status": r.verification_status,
                "source": r.source,
                "marked_at": r.marked_at.isoformat(),
                "date": r.marked_at.date().isoformat(),
            }
        )

    subject_wise = []
    for item in subj_summary.values():
        total = int(item["total"])
        pres = int(item["present"])
        subject_wise.append({**item, "percentage": round((pres / total) * 100.0, 1) if total else 0.0})

    total_all = len(records_list)
    pres_all = sum(1 for r in recs if r.status in ("present", "late", "excused"))
    return {
        "overall_percentage": round((pres_all / total_all) * 100.0, 1) if total_all else 100.0,
        "total_sessions": total_all,
        "present_sessions": pres_all,
        "subject_wise": subject_wise,
        "records": records_list,
    }


@router.get("/academics")
async def student_academics(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    subjects = {
        s.id: s
        for s in (
            await db.execute(select(Subject).where(Subject.course_id == stu.course_id))
        ).scalars().all()
    }
    results = (
        await db.execute(select(AcademicResult).where(AcademicResult.student_id == stu.id))
    ).scalars().all()

    subj_ids = list(subjects.keys())
    assignments = (
        (
            await db.execute(
                select(Assignment).where(Assignment.subject_id.in_(subj_ids)).order_by(Assignment.due_date.asc())
            )
        ).scalars().all()
        if subj_ids
        else []
    )
    subs = {
        s.assignment_id: s
        for s in (
            await db.execute(select(AssignmentSubmission).where(AssignmentSubmission.student_id == stu.id))
        ).scalars().all()
    }

    return {
        "cgpa": stu.cgpa,
        "results": [
            {
                "id": r.id,
                "subject_code": subjects[r.subject_id].code if r.subject_id in subjects else "",
                "subject_name": subjects[r.subject_id].name if r.subject_id in subjects else "",
                "assessment_name": r.assessment_name,
                "score": r.score,
                "max_score": r.max_score,
                "grade": r.grade,
                "recorded_date": r.recorded_date.isoformat(),
            }
            for r in results
        ],
        "assignments": [
            {
                "id": a.id,
                "subject_code": subjects[a.subject_id].code if a.subject_id in subjects else "",
                "title": a.title,
                "description": a.description,
                "due_date": a.due_date.isoformat(),
                "max_marks": a.max_marks,
                "submission_status": subs[a.id].status if a.id in subs else "pending",
                "marks_awarded": subs[a.id].marks_awarded if a.id in subs else None,
            }
            for a in assignments
        ],
    }


@router.post("/assignments/{assignment_id}/submit")
async def submit_assignment(
    assignment_id: int,
    payload: AssignmentSubmitRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    assign = (await db.execute(select(Assignment).where(Assignment.id == assignment_id))).scalar_one_or_none()
    if not assign:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    existing = (
        await db.execute(
            select(AssignmentSubmission).where(
                AssignmentSubmission.assignment_id == assignment_id,
                AssignmentSubmission.student_id == stu.id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.submission_text = payload.submission_text
        existing.submitted_at = datetime.now(timezone.utc)
        existing.status = "submitted"
    else:
        db.add(
            AssignmentSubmission(
                assignment_id=assignment_id,
                student_id=stu.id,
                submission_text=payload.submission_text,
                status="submitted",
            )
        )
        stu.reward_points += 20
    await db.commit()
    return {"status": "submitted"}


@router.get("/timetable")
async def student_timetable(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    rows = (
        await db.execute(
            select(Timetable, Subject, Classroom)
            .join(Subject, Timetable.subject_id == Subject.id)
            .join(Classroom, Timetable.classroom_id == Classroom.id)
            .where(Timetable.semester_id == stu.semester_id)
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
            "building": c.building,
            "floor": c.floor,
            "session_type": t.session_type,
        }
        for t, s, c in rows
    ]


@router.get("/library")
async def student_library(
    q: str = "",
    category: str = "",
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    books_q = select(LibraryBook)
    books = (await db.execute(books_q)).scalars().all()
    if q:
        ql = q.lower()
        books = [b for b in books if ql in b.title.lower() or ql in b.author.lower() or ql in b.category.lower()]
    if category:
        cl = category.lower()
        books = [b for b in books if cl in b.category.lower()]

    txs = (
        await db.execute(
            select(LibraryTransaction)
            .where(LibraryTransaction.student_id == stu.id)
            .order_by(desc(LibraryTransaction.borrowed_at))
        )
    ).scalars().all()
    all_books = {b.id: b for b in (await db.execute(select(LibraryBook))).scalars().all()}
    recommendations = await get_personalized_research_recommendations(db, stu)
    analytics = await get_library_analytics(db)

    return {
        "books": [
            {
                "id": b.id,
                "isbn": b.isbn,
                "rfid_tag_uid": b.rfid_tag_uid,
                "title": b.title,
                "author": b.author,
                "category": b.category,
                "shelf_location": b.shelf_location,
                "total_copies": b.total_copies,
                "available_copies": b.available_copies,
                "description": b.description,
            }
            for b in books
        ],
        "my_transactions": [
            {
                "id": tx.id,
                "book_id": tx.book_id,
                "book_title": all_books[tx.book_id].title if tx.book_id in all_books else "",
                "status": tx.status,
                "borrowed_at": tx.borrowed_at.isoformat(),
                "due_at": tx.due_at.isoformat(),
                "returned_at": tx.returned_at.isoformat() if tx.returned_at else None,
            }
            for tx in txs
        ],
        "research_recommendations": recommendations,
        "analytics": analytics,
    }


@router.post("/library/borrow")
async def borrow_book(
    payload: LibraryBorrowRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    book = (await db.execute(select(LibraryBook).where(LibraryBook.id == payload.book_id))).scalar_one_or_none()
    if not book or book.available_copies < 1:
        raise HTTPException(status_code=400, detail="Book is currently unavailable.")

    if payload.card_uid:
        card = (
            await db.execute(
                select(StudentRfidCard).where(
                    StudentRfidCard.card_uid == payload.card_uid.strip().upper(),
                    StudentRfidCard.student_id == stu.id,
                    StudentRfidCard.status == "active",
                )
            )
        ).scalar_one_or_none()
        if not card:
            raise HTTPException(status_code=400, detail="Provided RFID card is invalid or not active for your account.")

    book.available_copies -= 1
    due = datetime.now(timezone.utc) + timedelta(days=14)
    tx = LibraryTransaction(
        book_id=book.id,
        student_id=stu.id,
        card_uid=payload.card_uid,
        status="borrowed",
        due_at=due,
    )
    db.add(tx)
    await db.commit()
    return {"transaction_id": tx.id, "due_at": due.isoformat(), "status": "borrowed"}


@router.post("/library/return/{transaction_id}")
async def return_book(
    transaction_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    tx = (
        await db.execute(
            select(LibraryTransaction).where(
                LibraryTransaction.id == transaction_id,
                LibraryTransaction.student_id == stu.id,
                LibraryTransaction.status == "borrowed",
            )
        )
    ).scalar_one_or_none()
    if not tx:
        raise HTTPException(status_code=404, detail="Active borrowing transaction not found.")
    book = (await db.execute(select(LibraryBook).where(LibraryBook.id == tx.book_id))).scalar_one_or_none()
    if book:
        book.available_copies = min(book.total_copies, book.available_copies + 1)
    tx.status = "returned"
    tx.returned_at = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "returned"}


@router.post("/ai-assistant")
async def student_ai_assistant(
    payload: AssistantQueryRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await ask_campus_assistant(db, user=user, question=payload.question)


@router.get("/notifications")
async def get_notifications(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items = (
        await db.execute(
            select(Notification).where(Notification.user_id == user.id).order_by(desc(Notification.created_at)).limit(50)
        )
    ).scalars().all()
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "is_essential": n.is_essential,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in items
    ]


@router.post("/notifications/{notif_id}/read")
async def mark_notification_read(
    notif_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    n = (
        await db.execute(
            select(Notification).where(Notification.id == notif_id, Notification.user_id == user.id)
        )
    ).scalar_one_or_none()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    await db.commit()
    return {"status": "read"}


@router.put("/notification-preferences")
async def update_notification_preferences(
    payload: NotificationPrefUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pref = (
        await db.execute(select(NotificationPreference).where(NotificationPreference.user_id == user.id))
    ).scalar_one_or_none()
    if not pref:
        pref = NotificationPreference(user_id=user.id, **payload.model_dump())
        db.add(pref)
    else:
        for k, v in payload.model_dump().items():
            setattr(pref, k, v)
    await db.commit()
    return {"status": "updated", **payload.model_dump()}


@router.patch("/parent-consent")
async def update_parent_consent(
    consent: bool,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    stu.parent_notifications_consent = consent
    await db.commit()
    return {"parent_notifications_consent": stu.parent_notifications_consent}


@router.get("/team-matching")
async def list_team_posts(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    posts = (await db.execute(select(ProjectTeamPost).order_by(desc(ProjectTeamPost.created_at)))).scalars().all()
    students = {
        s.id: (s, u)
        for s, u in (await db.execute(select(Student, User).join(User, Student.user_id == User.id))).all()
    }
    return [
        {
            "id": p.id,
            "title": p.title,
            "author_name": students[p.student_id][1].full_name if p.student_id in students else "",
            "skills_offered": p.skills_offered,
            "skills_needed": p.skills_needed,
            "description": p.description,
            "status": p.status,
            "created_at": p.created_at.isoformat(),
        }
        for p in posts
    ]


@router.post("/team-matching")
async def create_team_post(
    payload: ProjectTeamCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stu = await _get_student_profile(db, user)
    post = ProjectTeamPost(student_id=stu.id, **payload.model_dump())
    db.add(post)
    await db.commit()
    return {"id": post.id, "title": post.title}


@router.get("/messages")
async def student_messages(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Module 2: Student <-> Faculty academic communication thread & assigned faculty contacts."""
    stu = await _get_student_profile(db, user)
    course_subjects = (
        await db.execute(select(Subject).where(Subject.course_id == stu.course_id))
    ).scalars().all()
    subj_map = {s.id: s for s in course_subjects}
    subj_ids = list(subj_map.keys())
    assigns = (
        (await db.execute(select(FacultySubjectAssignment).where(FacultySubjectAssignment.subject_id.in_(subj_ids)))).scalars().all()
        if subj_ids
        else []
    )
    fac_ids = {a.faculty_id for a in assigns}
    fac_rows = (
        (
            await db.execute(
                select(Faculty, User).join(User, Faculty.user_id == User.id).where(Faculty.id.in_(fac_ids))
            )
        ).all()
        if fac_ids
        else []
    )
    if not fac_rows:
        fac_rows = (await db.execute(select(Faculty, User).join(User, Faculty.user_id == User.id))).all()

    contacts = [
        {
            "user_id": fu.id,
            "full_name": fu.full_name,
            "email": fu.email,
            "designation": f.designation,
            "office_room": f.office_room,
        }
        for f, fu in fac_rows
    ]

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
        "faculty_contacts": contacts,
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
async def student_send_message(
    payload: AcademicMessageCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_student_profile(db, user)
    recipient = (await db.execute(select(User).where(User.id == payload.recipient_user_id))).scalar_one_or_none()
    if not recipient or not recipient.is_active:
        raise HTTPException(status_code=404, detail="Faculty recipient not found.")
    fac = (await db.execute(select(Faculty).where(Faculty.user_id == recipient.id))).scalar_one_or_none()
    if not fac:
        raise HTTPException(status_code=403, detail="Students can only message authorized faculty members.")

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
            title=f"Message from {user.full_name}",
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
