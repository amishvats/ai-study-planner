from datetime import time

from pydantic import BaseModel, Field, model_validator


class TimeBlock(BaseModel):
    day: int = Field(ge=0, le=6, description="0 = Monday ... 6 = Sunday")
    start: time
    end: time

    @model_validator(mode="after")
    def end_after_start(self) -> "TimeBlock":
        if self.end <= self.start:
            raise ValueError("end must be after start")
        return self


def _check_no_overlap(blocks: list[TimeBlock]) -> list[TimeBlock]:
    for day in range(7):
        day_blocks = sorted((b for b in blocks if b.day == day), key=lambda b: b.start)
        for earlier, later in zip(day_blocks, day_blocks[1:]):
            if later.start < earlier.end:
                raise ValueError(f"overlapping blocks on day {day}")
    return blocks


class AvailabilityUpdate(BaseModel):
    availability: list[TimeBlock] = Field(description="When the student CAN study")
    college_hours: list[TimeBlock] = Field(default_factory=list, description="Lecture times (never scheduled)")

    @model_validator(mode="after")
    def no_overlaps(self) -> "AvailabilityUpdate":
        _check_no_overlap(self.availability)
        _check_no_overlap(self.college_hours)
        return self


class AvailabilityRead(BaseModel):
    availability: list[TimeBlock]
    college_hours: list[TimeBlock]
