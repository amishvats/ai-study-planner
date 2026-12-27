from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.extraction import _int_between


# ---- what the AI returns (lenient: numbers are coerced, not rejected) ----
class MatchedQuestion(BaseModel):
    question: str = Field(description="The question, shortened to at most 200 characters")
    marks: Annotated[int, _int_between(0, 200, 0)] = Field(description="Marks for the question, or 0 if not stated")
    topic_id: Annotated[int, _int_between(0, 1_000_000_000, 0)] = Field(description="id of the best matching topic from the list, or 0 if none fits")


class PyqExtraction(BaseModel):
    questions: list[MatchedQuestion]


# ---- API ----
class PyqPreviewRequest(BaseModel):
    text: str = Field(min_length=20, max_length=40_000)


class PreviewQuestion(BaseModel):
    question: str
    marks: int
    topic_id: int          # 0 = the AI found no matching topic
    topic_title: str | None
    unit_title: str | None


class PyqPreview(BaseModel):
    questions: list[PreviewQuestion]
    unmatched: int


class ImportQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    marks: int | None = Field(default=None, ge=0, le=200)
    topic_id: int = Field(ge=1)


class PyqImportRequest(BaseModel):
    filename: str = Field(default="Pasted text", min_length=1, max_length=255)
    year: int | None = Field(default=None, ge=1990, le=2100)
    questions: list[ImportQuestion] = Field(min_length=1, max_length=300)


class PyqDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    year: int | None
    questions: int
    created_at: datetime
