from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.models.enums import Mode, SessionStatus


class PlanSettings(BaseModel):
    """What the student asks for. Also saved on the user, so 'rebalance' can reuse it."""

    mode: Mode
    # Normal mode: finish by this date (all subjects), with optional per-subject overrides.
    study_until: date | None = None
    subject_study_until: dict[int, date] = Field(default_factory=dict)
    # Crash mode: study the topics covering this share of past marks, or fit a time budget.
    coverage_percent: int = Field(default=70, ge=10, le=100)
    time_budget_minutes: int | None = Field(default=None, ge=30, le=10000)
    # Crash mode, "I only have this long": hours = starts now, back to back; days = today + next days in your free hours.
    # When set, it replaces coverage_percent as the thing that decides how many topics you study.
    crash_limit_unit: Literal["hours", "days"] | None = None
    crash_limit_amount: int | None = Field(default=None, ge=1, le=72)

    @model_validator(mode="after")
    def _limit_is_complete(self) -> "PlanSettings":
        if (self.crash_limit_unit is None) != (self.crash_limit_amount is None):
            raise ValueError("crash_limit_unit and crash_limit_amount go together")
        if self.crash_limit_unit == "days" and self.crash_limit_amount > 30:
            raise ValueError("days can be at most 30")
        return self

    @property
    def crash_limit(self) -> tuple[Literal["hours", "days"], int] | None:
        if self.crash_limit_unit and self.crash_limit_amount:
            return self.crash_limit_unit, self.crash_limit_amount
        return None


class WarningRead(BaseModel):
    code: str
    message: str
    subject_id: int | None
    minutes_short: int


class TopicRef(BaseModel):
    id: int
    title: str
    subject_id: int


class PlanSummary(BaseModel):
    mode: Mode
    plan_version: int
    sessions_created: int
    days_needed: int
    warnings: list[WarningRead]
    finish_dates: dict[int, date | None]
    unscheduled_topics: list[TopicRef]


class SessionRead(BaseModel):
    id: int
    date: date
    start_time: time
    end_time: time
    minutes: int
    mode: Mode
    status: SessionStatus
    completed_at: datetime | None
    subject_id: int
    subject_name: str
    topic_id: int
    topic_title: str


class SessionStatusUpdate(BaseModel):
    # "missed" is set by the system, never by the client.
    status: SessionStatus = Field(description="planned (undo), done or skipped")


class TodayRead(BaseModel):
    date: date
    sessions: list[SessionRead]
    done_today: int
    total_today: int
    current_streak: int
    longest_streak: int


class CrashTopicRead(BaseModel):
    topic_id: int
    title: str
    subject_id: int
    subject_name: str
    minutes: int
    share: float
    cumulative_share: float
    selected: bool


class CrashPreview(BaseModel):
    topics: list[CrashTopicRead]
    available_minutes: int | None = None   # study time the chosen window really offers (only for hours/days limits)
    subjects_without_data: list[int]
    selected_minutes: int
