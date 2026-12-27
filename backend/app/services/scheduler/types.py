"""Plain data types for the scheduler. No database, no FastAPI: just dataclasses.

Keeping the scheduler free of I/O is what makes it easy to test and to reason about.
The API layer converts ORM rows into these types, calls the scheduler, and saves the result.
"""

from dataclasses import dataclass, field
from datetime import date, time


def to_min(t: time) -> int:
    return t.hour * 60 + t.minute


def from_min(m: int) -> time:
    return time(m // 60, m % 60)


@dataclass(frozen=True)
class TimeBlock:
    """A weekly recurring window. day: 0 = Monday ... 6 = Sunday."""

    day: int
    start: time
    end: time


@dataclass(frozen=True)
class Slot:
    """A free stretch of time on one specific date."""

    date: date
    start: time
    end: time

    @property
    def minutes(self) -> int:
        return to_min(self.end) - to_min(self.start)


@dataclass(frozen=True)
class SubjectInput:
    id: int
    credits: int
    exam_date: date | None = None
    name: str = ""


@dataclass(frozen=True)
class TopicInput:
    id: int
    subject_id: int
    minutes: int          # minutes STILL to study (the caller subtracts finished work)
    order: int            # position within the subject's syllabus (unit order, then topic order)
    pyq_score: float = 0.0
    difficulty: int = 2   # 1 easy .. 3 hard
    title: str = ""


@dataclass(frozen=True)
class PlannedSession:
    date: date
    start: time
    end: time
    subject_id: int
    topic_id: int

    @property
    def minutes(self) -> int:
        return to_min(self.end) - to_min(self.start)


@dataclass(frozen=True)
class PlanWarning:
    code: str             # overflow | no_free_time | deadline_passed | no_priority_data | capped_by_exam
    message: str
    subject_id: int | None = None
    minutes_short: int = 0


@dataclass
class PlanResult:
    sessions: list[PlannedSession] = field(default_factory=list)
    warnings: list[PlanWarning] = field(default_factory=list)
    finish_dates: dict[int, date | None] = field(default_factory=dict)   # subject_id -> date, None if it doesn't fit
    unscheduled_topic_ids: list[int] = field(default_factory=list)

    @property
    def days_needed(self) -> int:
        return len({s.date for s in self.sessions})
