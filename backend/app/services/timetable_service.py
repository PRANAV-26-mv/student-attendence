from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.academic import Classroom, FacultySubjectAssignment, Subject, Timetable


DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
SLOTS = [
    ("09:00", "10:00"),
    ("10:00", "11:00"),
    ("11:00", "12:00"),
    ("13:00", "14:00"),
    ("14:00", "15:00"),
    ("15:00", "16:00"),
]


async def check_timetable_conflicts(
    db: AsyncSession,
    *,
    semester_id: int,
    classroom_id: int,
    faculty_id: int,
    day_of_week: str,
    start_time: str,
    exclude_id: int | None = None,
) -> list[str]:
    conflicts: list[str] = []
    q_room = select(Timetable).where(
        and_(
            Timetable.semester_id == semester_id,
            Timetable.classroom_id == classroom_id,
            Timetable.day_of_week == day_of_week,
            Timetable.start_time == start_time,
        )
    )
    q_fac = select(Timetable).where(
        and_(
            Timetable.semester_id == semester_id,
            Timetable.faculty_id == faculty_id,
            Timetable.day_of_week == day_of_week,
            Timetable.start_time == start_time,
        )
    )
    room_hit = (await db.execute(q_room)).scalar_one_or_none()
    if room_hit and room_hit.id != exclude_id:
        conflicts.append(f"Classroom already booked on {day_of_week} at {start_time}.")
    fac_hit = (await db.execute(q_fac)).scalar_one_or_none()
    if fac_hit and fac_hit.id != exclude_id:
        conflicts.append(f"Faculty member already scheduled on {day_of_week} at {start_time}.")
    return conflicts


async def suggest_alternative_slots(
    db: AsyncSession,
    *,
    semester_id: int,
    classroom_id: int,
    faculty_id: int,
    limit: int = 5,
) -> list[dict[str, str]]:
    existing = (
        await db.execute(select(Timetable).where(Timetable.semester_id == semester_id))
    ).scalars().all()
    room_busy = {(t.day_of_week, t.start_time) for t in existing if t.classroom_id == classroom_id}
    fac_busy = {(t.day_of_week, t.start_time) for t in existing if t.faculty_id == faculty_id}

    suggestions: list[dict[str, str]] = []
    for day in DAYS:
        for start, end in SLOTS:
            if (day, start) not in room_busy and (day, start) not in fac_busy:
                suggestions.append({"day_of_week": day, "start_time": start, "end_time": end})
                if len(suggestions) >= limit:
                    return suggestions
    return suggestions


async def generate_conflict_free_timetable(db: AsyncSession, *, semester_id: int) -> dict:
    """Constraint-based scheduler ensuring zero faculty/classroom/time collisions."""
    assignments = (
        await db.execute(
            select(FacultySubjectAssignment).where(FacultySubjectAssignment.semester_id == semester_id)
        )
    ).scalars().all()
    subjects = {s.id: s for s in (await db.execute(select(Subject))).scalars().all()}
    classrooms = [c for c in (await db.execute(select(Classroom).where(Classroom.is_available.is_(True)))).scalars().all() if c.room_type != "library"]
    existing = (
        await db.execute(select(Timetable).where(Timetable.semester_id == semester_id))
    ).scalars().all()

    room_busy = {(t.classroom_id, t.day_of_week, t.start_time) for t in existing}
    fac_busy = {(t.faculty_id, t.day_of_week, t.start_time) for t in existing}
    scheduled_subj_count: dict[int, int] = {}
    for t in existing:
        scheduled_subj_count[t.subject_id] = scheduled_subj_count.get(t.subject_id, 0) + 1

    created = 0
    unplaced: list[str] = []

    for assign in assignments:
        subj = subjects.get(assign.subject_id)
        if not subj:
            continue
        target_sessions = max(1, min(3, subj.weekly_hours))
        already = scheduled_subj_count.get(subj.id, 0)
        needed = max(0, target_sessions - already)

        candidate_rooms = [
            c for c in classrooms if (c.room_type == "lab") == subj.is_lab
        ] or classrooms

        for _ in range(needed):
            placed = False
            for day in DAYS:
                if placed:
                    break
                for start, end in SLOTS:
                    if (assign.faculty_id, day, start) in fac_busy:
                        continue
                    for room in candidate_rooms:
                        if (room.id, day, start) not in room_busy:
                            entry = Timetable(
                                subject_id=subj.id,
                                faculty_id=assign.faculty_id,
                                classroom_id=room.id,
                                semester_id=semester_id,
                                day_of_week=day,
                                start_time=start,
                                end_time=end,
                                session_type="lab" if subj.is_lab else "lecture",
                                is_demo_data=False,
                            )
                            db.add(entry)
                            room_busy.add((room.id, day, start))
                            fac_busy.add((assign.faculty_id, day, start))
                            created += 1
                            placed = True
                            break
                    if placed:
                        break
            if not placed:
                unplaced.append(subj.code)

    await db.commit()
    return {
        "created_slots": created,
        "unplaced_subjects": unplaced,
        "message": f"Scheduled {created} conflict-free timetable slots.",
    }
