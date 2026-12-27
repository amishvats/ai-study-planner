from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field


def _int_between(low: int, high: int, default: int):
    """LLMs return 40.0, "45" or 500. Coerce and clamp instead of rejecting the whole answer."""

    def convert(value: object) -> int:
        try:
            return max(low, min(high, round(float(value))))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return default

    return BeforeValidator(convert)


class ExtractedTopic(BaseModel):
    title: str = Field(description="Short topic name, at most 80 characters")
    estimated_minutes: Annotated[int, _int_between(10, 480, 45)] = Field(description="Study time in minutes, 15 to 120 typically")
    difficulty: Annotated[int, _int_between(1, 3, 2)] = Field(description="1 easy, 2 medium, 3 hard")


class ExtractedUnit(BaseModel):
    title: str = Field(description="Unit or module title, without the 'Unit 1' prefix")
    topics: list[ExtractedTopic]


class SyllabusExtraction(BaseModel):
    units: list[ExtractedUnit]
