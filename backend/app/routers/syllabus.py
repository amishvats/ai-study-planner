import asyncio

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.core.deps import CurrentUser, DbSession
from app.llm import LLMClient, get_llm
from app.models import Unit
from app.routers.subjects import get_owned_subject
from app.schemas.extraction import SyllabusExtraction
from app.schemas.unit import UnitCreate, UnitRead
from app.services.syllabus import UnreadablePdf, extract_syllabus, import_units, pdf_to_text

router = APIRouter(prefix="/subjects/{subject_id}/syllabus", tags=["syllabus"])

MAX_TEXT_CHARS = 40_000          # about 10k tokens: plenty for one subject's syllabus
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


class PreviewRequest(BaseModel):
    text: str = Field(min_length=20, max_length=MAX_TEXT_CHARS)


class ImportRequest(BaseModel):
    units: list[UnitCreate] = Field(min_length=1, max_length=60)


class ExtractedText(BaseModel):
    text: str
    chars: int


@router.post("/extract-text", response_model=ExtractedText)
async def extract_text(subject_id: int, file: UploadFile, db: DbSession, user: CurrentUser) -> ExtractedText:
    """Turn an uploaded PDF (or .txt) into text for the textarea. No AI involved, nothing is stored."""
    await get_owned_subject(db, user, subject_id)
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "That file is too large (10 MB maximum).")

    name = (file.filename or "").lower()
    if name.endswith(".txt"):
        text = data.decode("utf-8", errors="replace").strip()
    elif name.endswith(".pdf") or data.startswith(b"%PDF"):
        try:
            text = await asyncio.to_thread(pdf_to_text, data)   # pypdf is synchronous; keep it off the event loop
        except UnreadablePdf as e:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e))
    else:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Please upload a PDF or a .txt file.")
    if len(text) < 20:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "That file has no readable text.")
    return ExtractedText(text=text[:MAX_TEXT_CHARS], chars=len(text))


@router.post("/preview", response_model=SyllabusExtraction)
async def preview(subject_id: int, body: PreviewRequest, db: DbSession, user: CurrentUser, llm: LLMClient = Depends(get_llm)) -> SyllabusExtraction:
    """Ask the AI to find units and topics. NOTHING is saved: the student reviews the result first."""
    subject = await get_owned_subject(db, user, subject_id)
    return await extract_syllabus(llm, subject.name, body.text)


@router.post("/import", response_model=list[UnitRead], status_code=status.HTTP_201_CREATED)
async def import_syllabus(subject_id: int, body: ImportRequest, db: DbSession, user: CurrentUser) -> list[Unit]:
    """Save the units and topics the student approved. They are added after any existing units."""
    subject = await get_owned_subject(db, user, subject_id)
    if sum(len(u.topics) for u in body.units) > 500:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Too many topics in one import (500 maximum).")
    return await import_units(db, subject, body.units)
