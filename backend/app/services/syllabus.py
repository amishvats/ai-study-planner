from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PyPdfError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm import LLMClient, LLMError
from app.llm.prompts import SYLLABUS_SYSTEM, syllabus_user_prompt
from app.models import Subject, Topic, Unit
from app.schemas.extraction import ExtractedTopic, ExtractedUnit, SyllabusExtraction
from app.schemas.unit import UnitCreate

MAX_UNITS = 40
MAX_TOPICS_PER_UNIT = 60


def clean_extraction(raw: SyllabusExtraction) -> SyllabusExtraction:
    """Tidy up the model's answer: trim titles, drop empties and duplicates, cap the sizes."""
    units: list[ExtractedUnit] = []
    for u in raw.units[:MAX_UNITS]:
        seen: set[str] = set()
        topics: list[ExtractedTopic] = []
        for t in u.topics:
            title = " ".join(t.title.split())[:300]
            if title and title.lower() not in seen:
                seen.add(title.lower())
                topics.append(ExtractedTopic(title=title, estimated_minutes=t.estimated_minutes, difficulty=t.difficulty))
        title = " ".join(u.title.split())[:300]
        if title and topics:
            units.append(ExtractedUnit(title=title, topics=topics[:MAX_TOPICS_PER_UNIT]))
    return SyllabusExtraction(units=units)


async def extract_syllabus(llm: LLMClient, subject_name: str, text: str) -> SyllabusExtraction:
    raw = await llm.complete_json(system=SYLLABUS_SYSTEM, user=syllabus_user_prompt(subject_name, text), schema=SyllabusExtraction)
    result = clean_extraction(raw)
    if not result.units:
        raise LLMError("No study topics were found in that text. Make sure you pasted the syllabus content itself.", 422)
    return result


async def import_units(db: AsyncSession, subject: Subject, units: list[UnitCreate]) -> list[Unit]:
    """Append units (with their topics) after the subject's existing ones."""
    max_number, max_order = (
        await db.execute(select(func.coalesce(func.max(Unit.number), 0), func.coalesce(func.max(Unit.order), -1)).where(Unit.subject_id == subject.id))
    ).one()
    created = []
    for i, u in enumerate(units, start=1):
        created.append(
            Unit(
                subject_id=subject.id, title=u.title, number=max_number + i, order=max_order + i,
                topics=[Topic(order=j, **t.model_dump()) for j, t in enumerate(u.topics)],
            )
        )
    db.add_all(created)
    await db.commit()
    return created


class UnreadablePdf(Exception):
    pass


def pdf_to_text(data: bytes, max_pages: int = 100) -> str:
    """Extract selectable text. A scanned PDF has none, so we say so instead of returning an empty string."""
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise UnreadablePdf("This PDF is password-protected.")
        pages = [(p.extract_text() or "") for p in reader.pages[:max_pages]]
    except PyPdfError as e:
        raise UnreadablePdf("That file doesn't look like a valid PDF.") from e
    text = "\n\n".join(p.strip() for p in pages if p.strip())
    if len(text) < 20:
        raise UnreadablePdf("This PDF has no selectable text. It is probably a scan or photo, which we can't read yet. Try pasting the text instead.")
    return text
