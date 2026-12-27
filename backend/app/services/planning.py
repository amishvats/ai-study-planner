"""The glue between the database and the pure scheduler.

Loads a student's data, converts it into scheduler types, runs the scheduler and saves the result.
The scheduling logic itself lives in services/scheduler and knows nothing about the database.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, time

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import StudySession, Subject, Topic, Unit, User
from app.models.enums import SessionStatus
from app.schemas.schedule import PlanSettings
from app.services.scheduler import PlanResult, Slot, SubjectInput, TimeBlock, TopicInput, generate_plan
from app.services.scheduler.types import to_min


class NothingToPlan(Exception):
    pass


@dataclass
class PlannerInputs:
    subjects: list[SubjectInput]
    topics: list[TopicInput]
    availability: list[TimeBlock]
    college_hours: list[TimeBlock]
    busy: list[Slot]
    topic_titles: dict[int, str] = field(default_factory=dict)
    subject_names: dict[int, str] = field(default_factory=dict)


@dataclass
class PlanOutcome:
    result: PlanResult
    inputs: PlannerInputs
    plan_version: int
    sessions_created: int


def _blocks(raw: list[dict]) -> list[TimeBlock]:
    return [TimeBlock(b["day"], time.fromisoformat(b["start"]), time.fromisoformat(b["end"])) for b in raw or []]


async def mark_missed(db: AsyncSession, user: User, today: date) -> None:
    """Sessions from before today that were never completed become 'missed' (they stay as history)."""
    await db.execute(
        update(StudySession)
        .where(StudySession.user_id == user.id, StudySession.status == SessionStatus.planned, StudySession.date < today)
        .values(status=SessionStatus.missed)
    )


async def load_inputs(db: AsyncSession, user: User, today: date) -> PlannerInputs:
    subjects = list(await db.scalars(select(Subject).where(Subject.user_id == user.id).order_by(Subject.id)))

    # Minutes already studied per topic (completed sessions) are subtracted from what's left to plan.
    done_rows = (
        await db.execute(
            select(StudySession.topic_id, StudySession.start_time, StudySession.end_time).where(
                StudySession.user_id == user.id, StudySession.status == SessionStatus.done
            )
        )
    ).all()
    done_minutes: dict[int, int] = {}
    for topic_id, start, end in done_rows:
        done_minutes[topic_id] = done_minutes.get(topic_id, 0) + to_min(end) - to_min(start)

    topic_rows = (
        await db.execute(
            select(Topic, Unit.subject_id, Unit.order)
            .join(Unit, Topic.unit_id == Unit.id)
            .join(Subject, Unit.subject_id == Subject.id)
            .where(Subject.user_id == user.id)
        )
    ).all()
    topics = [
        TopicInput(
            id=t.id, subject_id=subject_id,
            minutes=max(0, t.estimated_minutes - done_minutes.get(t.id, 0)),
            order=unit_order * 1000 + t.order,           # unit first, then topic within the unit
            pyq_score=t.pyq_score, difficulty=t.difficulty, title=t.title,
        )
        for t, subject_id, unit_order in topic_rows
    ]

    # Time already used by completed sessions today or later can't be planned again.
    busy_rows = (
        await db.execute(
            select(StudySession.date, StudySession.start_time, StudySession.end_time).where(
                StudySession.user_id == user.id, StudySession.status == SessionStatus.done, StudySession.date >= today
            )
        )
    ).all()

    return PlannerInputs(
        subjects=[SubjectInput(s.id, s.credits, s.exam_date, s.name) for s in subjects],
        topics=topics,
        availability=_blocks(user.availability),
        college_hours=_blocks(user.college_hours),
        busy=[Slot(d, a, b) for d, a, b in busy_rows],
        topic_titles={t.id: t.title for t, _, _ in topic_rows},
        subject_names={s.id: s.name for s in subjects},
    )


def _study_until(settings: PlanSettings, subjects: list[SubjectInput]) -> date | dict[int, date] | None:
    if not settings.subject_study_until:
        return settings.study_until
    base = settings.study_until
    merged = {s.id: settings.subject_study_until.get(s.id, base) for s in subjects}
    return {k: v for k, v in merged.items() if v is not None}


async def generate_for_user(db: AsyncSession, user: User, settings: PlanSettings, now: datetime) -> PlanOutcome:
    today = now.date()
    await mark_missed(db, user, today)
    # Re-planning replaces the future 'planned' sessions. Completed and missed ones are kept as history.
    await db.execute(
        delete(StudySession).where(
            StudySession.user_id == user.id, StudySession.status == SessionStatus.planned, StudySession.date >= today
        )
    )

    inputs = await load_inputs(db, user, today)
    if not any(t.minutes > 0 for t in inputs.topics):
        await db.rollback()
        raise NothingToPlan("No topics left to plan. Add units and topics to a subject first.")

    result = generate_plan(
        settings.mode, inputs.subjects, inputs.topics, inputs.availability, inputs.college_hours, today,
        study_until=_study_until(settings, inputs.subjects),
        coverage_percent=settings.coverage_percent,
        time_budget_minutes=settings.time_budget_minutes,
        crash_limit=settings.crash_limit,
        now=now.time(), busy=inputs.busy,
    )

    # The counter lives with the saved settings: re-planning deletes old sessions, so they can't remember it.
    last_saved = (user.plan_settings or {}).get("plan_version", 0)
    last_on_sessions = await db.scalar(select(func.coalesce(func.max(StudySession.plan_version), 0)).where(StudySession.user_id == user.id))
    current_version = max(last_saved, last_on_sessions)

    if not result.sessions:
        # Nothing could be scheduled (no free time, Crash mode without past-paper data, ...).
        # Undo the clean-up above so a failed attempt never wipes the plan the student already has.
        await db.rollback()
        return PlanOutcome(result, inputs, current_version, 0)

    version = current_version + 1
    db.add_all(
        StudySession(
            user_id=user.id, subject_id=s.subject_id, topic_id=s.topic_id, date=s.date,
            start_time=s.start, end_time=s.end, mode=settings.mode, plan_version=version,
        )
        for s in result.sessions
    )
    user.plan_settings = {**settings.model_dump(mode="json"), "plan_version": version}
    await db.commit()
    return PlanOutcome(result, inputs, version, len(result.sessions))
