from typing import Any
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.academic import (
    AcademicResult,
    Classroom,
    Faculty,
    Student,
    Subject,
    Timetable,
)
from app.models.auth import User
from app.models.iot_attendance import AttendanceRecord, AttendanceSession
from app.models.library_campus import (
    AcademicNotice,
    LaboratoryAsset,
    LibraryBook,
    ResearchResource,
)


ADVISORY_DISCLAIMER = (
    "Explainable advisory insight derived from historical academic and attendance records. "
    "AI predictions are probabilistic indicators, not guaranteed outcomes."
)


async def compute_student_intelligence(db: AsyncSession, student_id: int) -> dict[str, Any]:
    stu = (await db.execute(select(Student).where(Student.id == student_id))).scalar_one_or_none()
    if not stu:
        return {}
    user = (await db.execute(select(User).where(User.id == stu.user_id))).scalar_one_or_none()

    records = (
        await db.execute(select(AttendanceRecord).where(AttendanceRecord.student_id == student_id))
    ).scalars().all()
    total_sessions = len(records)
    present_count = sum(1 for r in records if r.status in ("present", "late", "excused"))
    attendance_pct = round((present_count / total_sessions) * 100.0, 1) if total_sessions else 100.0

    results = (
        await db.execute(select(AcademicResult).where(AcademicResult.student_id == student_id))
    ).scalars().all()
    avg_score = (
        round(sum((r.score / max(r.max_score, 1.0)) * 100.0 for r in results) / len(results), 1)
        if results
        else round(stu.cgpa * 10.0, 1)
    )

    drivers: list[str] = []
    recommendations: list[str] = []
    faculty_actions: list[str] = []

    if attendance_pct < 75.0:
        drivers.append(f"Attendance rate is {attendance_pct}% ({present_count}/{total_sessions}), below the 75% campus threshold.")
        recommendations.append("Prioritize attending the next 4 consecutive sessions to restore eligibility above 75%.")
        faculty_actions.append("Schedule a 15-minute academic check-in and review missed session recordings.")
    else:
        drivers.append(f"Consistent attendance at {attendance_pct}% ({present_count}/{total_sessions} recorded sessions).")

    if avg_score < 70.0:
        drivers.append(f"Assessment average is {avg_score}%, indicating conceptual gaps in recent evaluations.")
        recommendations.append("Review recommended lab primers and book a faculty office-hour slot.")
        faculty_actions.append("Assign targeted practice sets and peer study group pairing.")
    else:
        drivers.append(f"Strong assessment trajectory averaging {avg_score}% across evaluated coursework.")
        recommendations.append("Explore advanced research papers in your department's curated library shelf.")

    risk_score = 0
    if attendance_pct < 75.0:
        risk_score += 55
    elif attendance_pct < 82.0:
        risk_score += 25
    if avg_score < 65.0:
        risk_score += 40
    elif avg_score < 75.0:
        risk_score += 20

    risk_level = "high" if risk_score >= 60 else "moderate" if risk_score >= 30 else "low"

    # Recommend relevant research & library items
    books = (await db.execute(select(LibraryBook).limit(3))).scalars().all()
    papers = (await db.execute(select(ResearchResource).limit(3))).scalars().all()

    return {
        "student_id": stu.id,
        "student_code": stu.student_code,
        "student_name": user.full_name if user else "",
        "attendance_percentage": attendance_pct,
        "total_recorded_sessions": total_sessions,
        "assessment_average": avg_score,
        "cgpa": stu.cgpa,
        "risk_level": risk_level,
        "risk_score": min(100, risk_score),
        "explainable_drivers": drivers,
        "student_recommendations": recommendations,
        "faculty_interventions": faculty_actions,
        "recommended_books": [
            {"id": b.id, "title": b.title, "author": b.author, "category": b.category}
            for b in books
        ],
        "recommended_research": [
            {"id": p.id, "title": p.title, "authors": p.authors, "category": p.category}
            for p in papers
        ],
        "disclaimer": ADVISORY_DISCLAIMER,
    }


async def _call_external_llm(system_prompt: str, user_prompt: str) -> str | None:
    settings = get_settings()
    provider = settings.AI_PROVIDER.lower()

    if provider in ("auto", "openai") and settings.OPENAI_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={
                        "model": settings.OPENAI_MODEL,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 450,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return data["choices"][0]["message"]["content"]
        except Exception:
            pass

    if provider in ("auto", "gemini") and settings.GEMINI_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
                resp = await client.post(
                    url,
                    json={
                        "contents": [
                            {"parts": [{"text": f"{system_prompt}\n\nUser question: {user_prompt}"}]}
                        ]
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return data["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            pass

    return None


async def ask_campus_assistant(
    db: AsyncSession,
    *,
    user: User,
    question: str,
) -> dict[str, Any]:
    """
    Role-scoped conversational Campus Assistant.
    Enforces strict authorization: students can ONLY query their own private records;
    attempts to query another student's private records are blocked.
    """
    q_lower = question.lower()
    role_name = user.role.name

    # Privacy guard: prevent students from fishing for other students' private records
    if role_name == "student" and any(
        phrase in q_lower
        for phrase in ("other student", "rohan", "sofia", "maya's attendance", "someone else", "all students' grades", "classmate's marks")
    ):
        own_name = user.full_name.lower()
        if own_name not in q_lower:
            return {
                "answer": "Privacy protection active: I can only share your own personal attendance, grades, and campus-wide public information (timetables, classrooms, library catalog, faculty directory, and lab availability).",
                "mode": "privacy_guard",
                "sources": ["RBAC Policy"],
            }

    # Build authorized context bundle
    context_lines: list[str] = [f"User: {user.full_name} (Role: {role_name})"]
    sources: list[str] = []

    if role_name == "student" and user.student_profile:
        intel = await compute_student_intelligence(db, user.student_profile.id)
        context_lines.append(
            f"Your Attendance: {intel.get('attendance_percentage')}% across {intel.get('total_recorded_sessions')} sessions; CGPA: {intel.get('cgpa')}; Risk: {intel.get('risk_level')}."
        )
        sources.append("Personal Academic & Attendance Records")

    rooms = (await db.execute(select(Classroom))).scalars().all()
    room_summary = ", ".join(
        f"{r.room_code} ({r.building} Fl.{r.floor}, {r.current_activity_status})" for r in rooms[:8]
    )
    context_lines.append(f"Classrooms & Activity: {room_summary}")
    sources.append("Campus Classrooms & PIR Activity")

    books = (await db.execute(select(LibraryBook).limit(6))).scalars().all()
    book_summary = ", ".join(f"{b.title} ({b.available_copies}/{b.total_copies} avail)" for b in books)
    context_lines.append(f"Library Books: {book_summary}")
    sources.append("Smart Digital Library")

    notices = (await db.execute(select(AcademicNotice).limit(4))).scalars().all()
    if notices:
        context_lines.append("Recent Notices: " + "; ".join(f"{n.title}: {n.content}" for n in notices))
        sources.append("Campus Notice Board")

    labs = (await db.execute(select(LaboratoryAsset).limit(6))).scalars().all()
    if labs:
        context_lines.append("Lab Assets: " + ", ".join(f"{l.name} [{l.status}]" for l in labs))
        sources.append("Laboratory Booking System")

    fac_rows = (
        await db.execute(select(Faculty, User).join(User, Faculty.user_id == User.id).limit(6))
    ).all()
    if fac_rows:
        context_lines.append(
            "Faculty Directory: " + ", ".join(f"{u.full_name} ({u.email}, Office {f.office_room})" for f, u in fac_rows)
        )

    tt_rows = (
        await db.execute(
            select(Timetable, Subject, Classroom)
            .join(Subject, Timetable.subject_id == Subject.id)
            .join(Classroom, Timetable.classroom_id == Classroom.id)
            .limit(8)
        )
    ).all()
    if tt_rows:
        context_lines.append(
            "Timetable Slots: "
            + ", ".join(f"{t.day_of_week} {t.start_time}-{t.end_time} {s.code}@{c.room_code}" for t, s, c in tt_rows)
        )
        sources.append("Smart Timetable")

    system_prompt = (
        "You are the Smart Campus Intelligence Platform (SCIP) Assistant. "
        "Answer concisely using ONLY the authorized campus context below. "
        "Never fabricate data or disclose private data of other students.\n\n"
        + "\n".join(context_lines)
    )

    external_reply = await _call_external_llm(system_prompt, question)
    if external_reply:
        return {"answer": external_reply, "mode": "llm_api", "sources": sources}

    # Grounded deterministic campus synthesis when external LLM keys are not configured
    if "attendance" in q_lower and role_name == "student" and user.student_profile:
        intel = await compute_student_intelligence(db, user.student_profile.id)
        answer = (
            f"Your current recorded attendance is {intel['attendance_percentage']}% "
            f"across {intel['total_recorded_sessions']} session(s), with risk status '{intel['risk_level']}'. "
            f"Guidance: {intel['student_recommendations'][0] if intel['student_recommendations'] else 'Keep up your consistent check-ins.'}"
        )
    elif "library" in q_lower or "book" in q_lower:
        answer = f"Available Digital Library highlights: {book_summary}."
    elif "timetable" in q_lower or "schedule" in q_lower or "class" in q_lower:
        tt_str = ", ".join(f"{t.day_of_week} {t.start_time} {s.code} in {c.room_code}" for t, s, c in tt_rows)
        answer = f"Upcoming campus timetable slots: {tt_str or 'No slots scheduled yet'}."
    elif "lab" in q_lower or "equipment" in q_lower:
        lab_str = ", ".join(f"{l.name} ({l.status})" for l in labs)
        answer = f"Laboratory equipment status: {lab_str or 'No lab equipment registered'}."
    elif "faculty" in q_lower or "professor" in q_lower or "contact" in q_lower:
        fac_str = ", ".join(f"{u.full_name} — {u.email} (Office {f.office_room})" for f, u in fac_rows)
        answer = f"Faculty contacts: {fac_str}."
    elif "notice" in q_lower or "announcement" in q_lower:
        n_str = "; ".join(f"{n.title}: {n.content}" for n in notices)
        answer = f"Latest campus notices: {n_str or 'None posted'}."
    else:
        answer = (
            f"Here is your campus snapshot: {room_summary}. "
            f"Recent notices: {len(notices)} active. Ask me about your attendance, timetable, library books, faculty contacts, or lab equipment."
        )

    return {"answer": answer, "mode": "campus_knowledge_engine", "sources": sources}


def run_what_if_simulation(
    *,
    current_rooms: int,
    current_students: int,
    target_utilization_pct: float,
    eco_hvac_enabled: bool,
    pir_auto_cutoff: bool,
) -> dict[str, Any]:
    """Campus What-If Simulator for room utilization and energy savings."""
    base_kwh_per_room_day = 18.5
    hvac_factor = 0.78 if eco_hvac_enabled else 1.0
    pir_factor = 0.74 if pir_auto_cutoff else 1.0
    projected_daily_kwh = round(current_rooms * base_kwh_per_room_day * hvac_factor * pir_factor, 2)
    baseline_daily_kwh = round(current_rooms * base_kwh_per_room_day, 2)
    savings_pct = round(((baseline_daily_kwh - projected_daily_kwh) / max(baseline_daily_kwh, 1.0)) * 100, 1)
    effective_capacity = int(current_rooms * 45 * (target_utilization_pct / 100.0))
    capacity_headroom = effective_capacity - current_students

    return {
        "baseline_daily_kwh": baseline_daily_kwh,
        "projected_daily_kwh": projected_daily_kwh,
        "estimated_energy_savings_pct": savings_pct,
        "effective_seat_capacity": effective_capacity,
        "capacity_headroom_students": capacity_headroom,
        "recommendation": (
            "PIR-linked HVAC cutoff + Eco schedule maintains seat capacity while cutting idle energy."
            if capacity_headroom >= 0
            else "Additional classrooms or staggered timetable shifts recommended to avoid peak congestion."
        ),
    }
