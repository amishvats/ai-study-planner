from collections.abc import Iterable, Sequence
from datetime import date, time

from app.models.enums import Mode
from app.services.scheduler.crash import CrashLimit, crash_window, plan_crash, rank_crash_topics, select_crash_topics
from app.services.scheduler.blocks import BLOCK_MAX
from app.services.scheduler.normal import plan_normal
from app.services.scheduler.types import (
    PlannedSession, PlanResult, PlanWarning, Slot, SubjectInput, TimeBlock, TopicInput,
)


def merge_adjacent(sessions: Sequence[PlannedSession]) -> list[PlannedSession]:
    """Join back-to-back blocks of the same topic into one, as long as the result is still a sensible block.

    The planners work block by block, so a topic can come out as e.g. 25 min + 35 min touching each other.
    Showing that as one 60-minute session is calmer. We never merge past BLOCK_MAX, so long topics stay
    split into focused chunks.
    """
    merged: list[PlannedSession] = []
    for s in sorted(sessions, key=lambda x: (x.date, x.start)):
        prev = merged[-1] if merged else None
        if (
            prev and prev.date == s.date and prev.topic_id == s.topic_id and prev.subject_id == s.subject_id
            and prev.end == s.start and prev.minutes + s.minutes <= BLOCK_MAX
        ):
            merged[-1] = PlannedSession(prev.date, prev.start, s.end, prev.subject_id, prev.topic_id)
        else:
            merged.append(s)
    return merged


def generate_plan(
    mode: Mode,
    subjects: Sequence[SubjectInput],
    topics: Sequence[TopicInput],
    availability: Sequence[TimeBlock],
    college_hours: Sequence[TimeBlock],
    today: date,
    *,
    study_until: date | dict[int, date] | None = None,   # normal mode: one date, or per subject
    coverage_percent: int = 70,                   # crash mode
    time_budget_minutes: int | None = None,       # crash mode
    crash_limit: CrashLimit | None = None,        # crash mode: ("hours"|"days", n) = the time the student really has
    now: time | None = None,
    busy: Iterable[Slot] = (),
) -> PlanResult:
    if mode == Mode.normal:
        result = plan_normal(subjects, topics, availability, college_hours, today, study_until=study_until, now=now, busy=busy)
    else:
        result = plan_crash(
            subjects, topics, availability, college_hours, today,
            coverage_percent=coverage_percent, time_budget_minutes=time_budget_minutes, limit=crash_limit, now=now, busy=busy,
        )
    result.sessions = merge_adjacent(result.sessions)
    return result


__all__ = [
    "generate_plan", "merge_adjacent", "plan_normal", "plan_crash", "crash_window", "CrashLimit", "rank_crash_topics", "select_crash_topics",
    "PlannedSession", "PlanResult", "PlanWarning", "Slot", "SubjectInput", "TimeBlock", "TopicInput",
]
