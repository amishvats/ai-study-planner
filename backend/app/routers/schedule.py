from datetime import date, time, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession, Now
from app.models import StudySession
from app.models.enums import SessionStatus
from app.schemas.schedule import (
    CrashPreview, CrashTopicRead, PlanSettings, PlanSummary, SessionRead, TodayRead, TopicRef, WarningRead,
)
from app.schemas.unit import ReorderRequest
from app.services.planning import NothingToPlan, PlanOutcome, generate_for_user, load_inputs, mark_missed
from app.services.reorder_day import merge_intervals, reflow
from app.services.scheduler import crash_window, rank_crash_topics, select_crash_topics
from app.services.streaks import refresh_streak

router = APIRouter(prefix="/schedule", tags=["schedule"])


def session_read(s: StudySession) -> SessionRead:
    return SessionRead(
        id=s.id, date=s.date, start_time=s.start_time, end_time=s.end_time,
        minutes=(s.end_time.hour * 60 + s.end_time.minute) - (s.start_time.hour * 60 + s.start_time.minute),
        mode=s.mode, status=s.status, completed_at=s.completed_at,
        subject_id=s.subject_id, subject_name=s.subject.name, topic_id=s.topic_id, topic_title=s.topic.title,
    )


def summary(outcome: PlanOutcome, settings: PlanSettings) -> PlanSummary:
    titles = outcome.inputs.topic_titles
    subject_of = {t.id: t.subject_id for t in outcome.inputs.topics}
    return PlanSummary(
        mode=settings.mode,
        plan_version=outcome.plan_version,
        sessions_created=outcome.sessions_created,
        days_needed=outcome.result.days_needed,
        warnings=[WarningRead(code=w.code, message=w.message, subject_id=w.subject_id, minutes_short=w.minutes_short) for w in outcome.result.warnings],
        finish_dates=outcome.result.finish_dates,
        unscheduled_topics=[TopicRef(id=i, title=titles[i], subject_id=subject_of[i]) for i in outcome.result.unscheduled_topic_ids],
    )


async def run_plan(settings: PlanSettings, db: DbSession, user: CurrentUser, now: Now) -> PlanSummary:
    for d in [settings.study_until, *settings.subject_study_until.values()]:
        if d is not None and d < now.date():
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "study_until cannot be in the past")
    try:
        outcome = await generate_for_user(db, user, settings, now)
    except NothingToPlan as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    return summary(outcome, settings)


@router.post("/generate", response_model=PlanSummary)
async def generate(body: PlanSettings, db: DbSession, user: CurrentUser, now: Now) -> PlanSummary:
    """Build (or rebuild) the plan. Completed sessions are kept; future planned ones are replaced."""
    return await run_plan(body, db, user, now)


@router.post("/rebalance", response_model=PlanSummary)
async def rebalance(db: DbSession, user: CurrentUser, now: Now) -> PlanSummary:
    """One-click re-plan with the same settings as last time (missed work gets scheduled again)."""
    if not user.plan_settings:
        raise HTTPException(status.HTTP_409_CONFLICT, "No plan to rebalance yet. Generate one first.")
    return await run_plan(PlanSettings.model_validate(user.plan_settings), db, user, now)


@router.get("", response_model=list[SessionRead])
async def list_sessions(
    db: DbSession, user: CurrentUser, now: Now,
    from_: date | None = Query(default=None, alias="from"), to: date | None = None,
) -> list[SessionRead]:
    start = from_ or now.date()
    end = to or start + timedelta(days=6)
    await mark_missed(db, user, now.date())
    await db.commit()
    rows = await db.scalars(
        select(StudySession)
        .where(StudySession.user_id == user.id, StudySession.date >= start, StudySession.date <= end)
        .order_by(StudySession.date, StudySession.start_time)
    )
    return [session_read(s) for s in rows.unique()]   # unique(): required with joined eager loading


@router.get("/today", response_model=TodayRead)
async def today(db: DbSession, user: CurrentUser, now: Now) -> TodayRead:
    await mark_missed(db, user, now.date())
    await refresh_streak(db, user, now)      # a streak can lapse just by a day passing
    await db.commit()
    rows = await db.scalars(
        select(StudySession).where(StudySession.user_id == user.id, StudySession.date == now.date()).order_by(StudySession.start_time)
    )
    sessions = [session_read(s) for s in rows.unique()]
    return TodayRead(
        date=now.date(), sessions=sessions, total_today=len(sessions),
        done_today=sum(s.status.value == "done" for s in sessions),
        current_streak=user.current_streak, longest_streak=user.longest_streak,
    )


@router.put("/today/order", response_model=TodayRead)
async def reorder_today(body: ReorderRequest, db: DbSession, user: CurrentUser, now: Now) -> TodayRead:
    """Study today's planned sessions in a different order. The sessions swap places and their times follow.

    `ids` must list every planned session of today exactly once. Done and skipped sessions keep their times.
    """
    rows = (await db.scalars(select(StudySession).where(StudySession.user_id == user.id, StudySession.date == now.date()))).unique().all()
    planned = {s.id: s for s in rows if s.status == SessionStatus.planned}
    if sorted(body.ids) != sorted(planned):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The list must contain every planned session of today exactly once.")

    def mins(t) -> int:
        return t.hour * 60 + t.minute

    free = merge_intervals([(mins(s.start_time), mins(s.end_time)) for s in planned.values()])
    new_order = [planned[i] for i in body.ids]
    starts = reflow([mins(s.end_time) - mins(s.start_time) for s in new_order], free)
    if starts is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Those sessions don't fit in that order around the gaps in your day. Try a smaller move.")
    for session, start in zip(new_order, starts):
        length = mins(session.end_time) - mins(session.start_time)
        session.start_time, session.end_time = time(start // 60, start % 60), time((start + length) // 60, (start + length) % 60)
    await db.commit()
    return await today(db, user, now)


@router.get("/crash-preview", response_model=CrashPreview)
async def crash_preview(
    db: DbSession, user: CurrentUser, now: Now,
    coverage_percent: int = Query(default=70, ge=10, le=100), time_budget_minutes: int | None = Query(default=None, ge=30),
    limit_unit: Literal["hours", "days"] | None = None, limit_amount: int | None = Query(default=None, ge=1, le=72),
) -> CrashPreview:
    """The ranked 'important topics' list with running coverage, so the UI slider can show the effect."""
    if (limit_unit is None) != (limit_amount is None) or (limit_unit == "days" and (limit_amount or 0) > 30):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "limit_unit and limit_amount go together (days: at most 30)")
    inputs = await load_inputs(db, user, now.date())
    ranked = rank_crash_topics(inputs.subjects, inputs.topics)
    available = None
    if limit_unit and limit_amount:
        _, available = crash_window((limit_unit, limit_amount), inputs.availability, inputs.college_hours, now.date(), now.time(), inputs.busy)
        picked = {r.topic.id for r in select_crash_topics(ranked, time_budget_minutes=available)}
    else:
        picked = {r.topic.id for r in select_crash_topics(ranked, coverage_percent, time_budget_minutes)}
    with_data = {r.topic.subject_id for r in ranked}
    return CrashPreview(
        topics=[
            CrashTopicRead(
                topic_id=r.topic.id, title=r.topic.title, subject_id=r.topic.subject_id,
                subject_name=inputs.subject_names[r.topic.subject_id], minutes=r.topic.minutes,
                share=round(r.share, 4), cumulative_share=round(r.cumulative_share, 4), selected=r.topic.id in picked,
            )
            for r in ranked
        ],
        subjects_without_data=[s.id for s in inputs.subjects if s.id not in with_data and any(t.subject_id == s.id for t in inputs.topics)],
        selected_minutes=sum(r.topic.minutes for r in ranked if r.topic.id in picked),
        available_minutes=available,
    )
