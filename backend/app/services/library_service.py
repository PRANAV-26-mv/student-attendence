from datetime import datetime, timedelta, timezone
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.academic import Student, Subject
from app.models.auth import User
from app.models.iot_attendance import Device, DeviceEvent, StudentRfidCard
from app.models.library_campus import (
    LibraryBook,
    LibraryTransaction,
    Notification,
    ResearchResource,
)
from app.services.audit_service import record_audit_log
from app.services.realtime import realtime_hub


async def get_library_analytics(db: AsyncSession) -> dict:
    books = (await db.execute(select(LibraryBook))).scalars().all()
    txs = (await db.execute(select(LibraryTransaction))).scalars().all()
    rfid_scans = (
        await db.execute(
            select(func.count(DeviceEvent.id)).where(DeviceEvent.event_type == "library_scan")
        )
    ).scalar() or 0

    now = datetime.now(timezone.utc)
    active_loans = 0
    overdue_loans = 0
    for tx in txs:
        if tx.status == "borrowed":
            active_loans += 1
            due = tx.due_at if tx.due_at.tzinfo else tx.due_at.replace(tzinfo=timezone.utc)
            if due < now:
                overdue_loans += 1

    categories: dict[str, int] = {}
    for b in books:
        categories[b.category] = categories.get(b.category, 0) + b.total_copies

    return {
        "total_titles": len(books),
        "total_copies": sum(b.total_copies for b in books),
        "available_copies": sum(b.available_copies for b in books),
        "active_loans": active_loans,
        "overdue_loans": overdue_loans,
        "total_transactions": len(txs),
        "rfid_kiosk_scans": rfid_scans,
        "categories": [{"category": k, "copies": v} for k, v in sorted(categories.items())],
    }


async def get_personalized_research_recommendations(
    db: AsyncSession,
    student: Student,
) -> list[dict]:
    """Ranks research papers using the student's enrolled subjects, borrowed book categories, and keywords."""
    subjects = (
        await db.execute(select(Subject).where(Subject.course_id == student.course_id))
    ).scalars().all()
    txs = (
        await db.execute(select(LibraryTransaction).where(LibraryTransaction.student_id == student.id))
    ).scalars().all()
    borrowed_book_ids = {t.book_id for t in txs}
    borrowed_books = (
        (await db.execute(select(LibraryBook).where(LibraryBook.id.in_(borrowed_book_ids)))).scalars().all()
        if borrowed_book_ids
        else []
    )

    interest_tokens: set[str] = set()
    borrowed_cats: set[str] = set()
    for s in subjects:
        for tok in (s.name + " " + s.code).lower().replace("&", " ").split():
            if len(tok) >= 3:
                interest_tokens.add(tok)
    for b in borrowed_books:
        borrowed_cats.add(b.category.lower())
        for tok in (b.title + " " + b.category).lower().split():
            if len(tok) >= 3:
                interest_tokens.add(tok)

    papers = (await db.execute(select(ResearchResource))).scalars().all()
    scored = []
    for p in papers:
        p_tags = {t.strip().lower() for t in (p.tags or "").split(",") if t.strip()}
        p_words = set((p.title + " " + p.category + " " + p.abstract).lower().split()) | p_tags
        overlap = sorted(interest_tokens & p_words)
        cat_match = p.category.lower() in borrowed_cats
        score = min(99, 55 + len(overlap) * 10 + (18 if cat_match else 0))

        reasons = []
        if cat_match:
            reasons.append(f"Matches your borrowed library category ({p.category})")
        if overlap:
            reasons.append(f"Aligns with coursework/topics: {', '.join(overlap[:4])}")
        if not reasons:
            reasons.append(f"Recommended core reading in {p.category}")

        scored.append(
            {
                "id": p.id,
                "title": p.title,
                "authors": p.authors,
                "category": p.category,
                "tags": p.tags,
                "abstract": p.abstract,
                "url": p.url,
                "published_year": p.published_year,
                "match_score": score,
                "match_reason": "; ".join(reasons),
            }
        )

    scored.sort(key=lambda item: item["match_score"], reverse=True)
    return scored


async def process_library_kiosk_scan(
    db: AsyncSession,
    *,
    device: Device,
    tag_uid: str,
    borrower_card_uid: str | None = None,
    action: str = "auto",
) -> dict:
    """
    Handles Module 1 ESP32 + RC522 RFID Kiosk taps for both:
    - Student RFID ID Cards (authenticates/pairs the borrower on the kiosk)
    - Book RFID Tags (borrows or returns the book for the paired student)
    """
    normalized = tag_uid.strip().upper()
    now = datetime.now(timezone.utc)

    # Case A: Tapped tag is a Student RFID Card
    card = (
        await db.execute(select(StudentRfidCard).where(StudentRfidCard.card_uid == normalized))
    ).scalar_one_or_none()
    if card:
        if card.status != "active":
            db.add(
                DeviceEvent(
                    device_id=device.id,
                    card_uid=normalized,
                    event_type="library_scan",
                    severity="warning",
                    outcome=f"card_{card.status}",
                    message=f"Blocked library card tap ({card.status})",
                )
            )
            await db.commit()
            return {
                "status": "blocked",
                "mode": "library_kiosk",
                "message": f"Card {card.status}",
                "oled_line1": "CARD BLOCKED",
                "oled_line2": normalized,
                "buzzer": "error",
            }

        stu = (await db.execute(select(Student).where(Student.id == card.student_id))).scalar_one_or_none()
        stu_user = (await db.execute(select(User).where(User.id == stu.user_id))).scalar_one_or_none() if stu else None
        if not stu or not stu_user or not stu_user.is_active:
            return {
                "status": "blocked",
                "mode": "library_kiosk",
                "message": "Student account inactive",
                "oled_line1": "ACCOUNT INACTIVE",
                "oled_line2": normalized,
                "buzzer": "error",
            }

        device.active_kiosk_student_id = stu.id
        device.active_kiosk_expires_at = now + timedelta(minutes=2)

        active_loans = (
            await db.execute(
                select(LibraryTransaction).where(
                    LibraryTransaction.student_id == stu.id,
                    LibraryTransaction.status == "borrowed",
                )
            )
        ).scalars().all()

        db.add(
            DeviceEvent(
                device_id=device.id,
                card_uid=normalized,
                event_type="library_scan",
                severity="info",
                outcome="student_paired",
                message=f"Library kiosk paired with {stu.student_code} ({len(active_loans)} active loans)",
            )
        )
        await db.commit()
        return {
            "status": "student_paired",
            "mode": "library_kiosk",
            "student_name": stu_user.full_name,
            "student_code": stu.student_code,
            "active_loans_count": len(active_loans),
            "message": f"Tap book tag ({len(active_loans)} active)",
            "oled_line1": stu_user.full_name[:18],
            "oled_line2": f"Tap book ({len(active_loans)} out)",
            "buzzer": "queued",
        }

    # Case B: Tapped tag is a Library Book RFID Tag
    book = (
        await db.execute(select(LibraryBook).where(LibraryBook.rfid_tag_uid == normalized))
    ).scalar_one_or_none()
    if not book:
        db.add(
            DeviceEvent(
                device_id=device.id,
                card_uid=normalized,
                event_type="library_scan",
                severity="warning",
                outcome="unknown_tag",
                message=f"Unregistered library RFID tag {normalized}",
            )
        )
        await db.commit()
        return {
            "status": "invalid_card",
            "mode": "library_kiosk",
            "message": "Unknown RFID tag",
            "oled_line1": "UNKNOWN TAG",
            "oled_line2": normalized,
            "buzzer": "error",
        }

    # Resolve borrower student (explicit borrower_card_uid OR paired kiosk session)
    borrower_student: Student | None = None
    borrower_uid_used: str | None = None
    if borrower_card_uid:
        b_uid = borrower_card_uid.strip().upper()
        b_card = (
            await db.execute(
                select(StudentRfidCard).where(
                    StudentRfidCard.card_uid == b_uid,
                    StudentRfidCard.status == "active",
                )
            )
        ).scalar_one_or_none()
        if b_card:
            borrower_student = (await db.execute(select(Student).where(Student.id == b_card.student_id))).scalar_one_or_none()
            borrower_uid_used = b_uid
    elif device.active_kiosk_student_id and device.active_kiosk_expires_at:
        exp = device.active_kiosk_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp >= now:
            borrower_student = (
                await db.execute(select(Student).where(Student.id == device.active_kiosk_student_id))
            ).scalar_one_or_none()
            s_card = (
                await db.execute(
                    select(StudentRfidCard).where(
                        StudentRfidCard.student_id == device.active_kiosk_student_id,
                        StudentRfidCard.status == "active",
                    )
                )
            ).scalar_one_or_none()
            borrower_uid_used = s_card.card_uid if s_card else None

    if not borrower_student:
        return {
            "status": "pair_student_first",
            "mode": "library_kiosk",
            "book_title": book.title,
            "message": "Tap Student ID first",
            "oled_line1": "SCAN ID FIRST",
            "oled_line2": book.title[:18],
            "buzzer": "error",
        }

    borrower_user = (await db.execute(select(User).where(User.id == borrower_student.user_id))).scalar_one()

    # Check if student already has this book borrowed -> return flow
    active_tx = (
        await db.execute(
            select(LibraryTransaction)
            .where(
                LibraryTransaction.book_id == book.id,
                LibraryTransaction.student_id == borrower_student.id,
                LibraryTransaction.status == "borrowed",
            )
            .order_by(desc(LibraryTransaction.borrowed_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    if active_tx and action in ("auto", "return"):
        active_tx.status = "returned"
        active_tx.returned_at = now
        book.available_copies = min(book.total_copies, book.available_copies + 1)
        db.add(
            DeviceEvent(
                device_id=device.id,
                card_uid=normalized,
                event_type="library_scan",
                severity="info",
                outcome="returned",
                message=f"Returned '{book.title}' by {borrower_student.student_code}",
            )
        )
        db.add(
            Notification(
                user_id=borrower_user.id,
                title="Library Book Returned",
                message=f"'{book.title}' (RFID {normalized}) returned via Digital Library kiosk.",
                category="library",
                is_essential=False,
            )
        )
        await record_audit_log(
            db,
            actor_user_id=borrower_user.id,
            action="library.rfid_return",
            entity_type="library_transaction",
            entity_id=str(active_tx.id),
            details=f"Returned {book.title} ({normalized}) on {device.device_uid}",
        )
        await db.commit()
        await realtime_hub.broadcast(
            "library.transaction",
            {
                "action": "returned",
                "book_title": book.title,
                "rfid_tag_uid": normalized,
                "student_code": borrower_student.student_code,
                "student_name": borrower_user.full_name,
            },
        )
        return {
            "status": "returned",
            "mode": "library_kiosk",
            "book_title": book.title,
            "student_name": borrower_user.full_name,
            "available_copies": book.available_copies,
            "message": "Book returned",
            "oled_line1": "BOOK RETURNED",
            "oled_line2": book.title[:18],
            "buzzer": "success",
        }

    # Borrow flow
    if book.available_copies < 1:
        return {
            "status": "unavailable",
            "mode": "library_kiosk",
            "book_title": book.title,
            "message": "No copies available",
            "oled_line1": "OUT OF STOCK",
            "oled_line2": book.title[:18],
            "buzzer": "error",
        }

    book.available_copies -= 1
    due_at = now + timedelta(days=14)
    tx = LibraryTransaction(
        book_id=book.id,
        student_id=borrower_student.id,
        card_uid=borrower_uid_used,
        status="borrowed",
        due_at=due_at,
    )
    db.add(tx)
    await db.flush()
    db.add(
        DeviceEvent(
            device_id=device.id,
            card_uid=normalized,
            event_type="library_scan",
            severity="info",
            outcome="borrowed",
            message=f"Borrowed '{book.title}' by {borrower_student.student_code}",
        )
    )
    db.add(
        Notification(
            user_id=borrower_user.id,
            title="Library Book Borrowed",
            message=f"Borrowed '{book.title}' via RFID kiosk. Due date: {due_at.date().isoformat()}.",
            category="library",
            is_essential=False,
        )
    )
    await record_audit_log(
        db,
        actor_user_id=borrower_user.id,
        action="library.rfid_borrow",
        entity_type="library_transaction",
        entity_id=str(tx.id),
        details=f"Borrowed {book.title} ({normalized}) on {device.device_uid}",
    )
    await db.commit()
    await realtime_hub.broadcast(
        "library.transaction",
        {
            "action": "borrowed",
            "book_title": book.title,
            "rfid_tag_uid": normalized,
            "student_code": borrower_student.student_code,
            "student_name": borrower_user.full_name,
            "due_at": due_at.isoformat(),
        },
    )
    return {
        "status": "borrowed",
        "mode": "library_kiosk",
        "transaction_id": tx.id,
        "book_title": book.title,
        "student_name": borrower_user.full_name,
        "due_at": due_at.isoformat(),
        "message": f"Due {due_at.date().isoformat()}",
        "oled_line1": "BOOK BORROWED",
        "oled_line2": book.title[:18],
        "buzzer": "success",
    }
