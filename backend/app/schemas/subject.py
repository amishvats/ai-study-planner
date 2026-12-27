from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import APP_TZ


def _not_in_past(value: date | None) -> date | None:
    if value is not None and value < datetime.now(APP_TZ).date():
        raise ValueError("exam_date cannot be in the past")
    return value


class SubjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    credits: int = Field(default=3, ge=1, le=4)
    exam_date: date | None = None

    _check_exam = field_validator("exam_date")(_not_in_past)


class SubjectUpdate(BaseModel):
    """Every field optional: PATCH only changes what the client actually sends."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    credits: int | None = Field(default=None, ge=1, le=4)
    exam_date: date | None = None

    _check_exam = field_validator("exam_date")(_not_in_past)


class SubjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str | None
    credits: int
    exam_date: date | None
    created_at: datetime
