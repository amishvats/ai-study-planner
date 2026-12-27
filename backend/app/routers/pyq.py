from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession
from app.llm import LLMClient, get_llm
from app.models import PyqMatch, UploadedDocument
from app.models.enums import DocStatus, DocType
from app.routers.subjects import get_owned_subject
from app.schemas.pyq import PyqDocumentRead, PyqImportRequest, PyqPreview, PyqPreviewRequest
from app.services.pyq import match_questions, question_counts, recompute_scores, topic_catalog

router = APIRouter(prefix="/subjects/{subject_id}/pyq", tags=["past papers"])
# To read a paper's text from a PDF, use POST /subjects/{id}/syllabus/extract-text: same job, same endpoint.


@router.post("/preview", response_model=PyqPreview)
async def preview(subject_id: int, body: PyqPreviewRequest, db: DbSession, user: CurrentUser, llm: LLMClient = Depends(get_llm)) -> PyqPreview:
    """Ask the AI which topic each question belongs to. NOTHING is saved: the student reviews it first."""
    subject = await get_owned_subject(db, user, subject_id)
    catalog = await topic_catalog(db, subject.id)
    if not catalog:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "This subject has no topics yet. Add or import its syllabus first, so questions have something to match.")
    return await match_questions(llm, subject.name, catalog, body.text)


@router.post("/import", response_model=PyqDocumentRead, status_code=status.HTTP_201_CREATED)
async def import_paper(subject_id: int, body: PyqImportRequest, db: DbSession, user: CurrentUser) -> PyqDocumentRead:
    """Save the approved matches and recalculate every topic's past-paper weight."""
    subject = await get_owned_subject(db, user, subject_id)
    catalog = await topic_catalog(db, subject.id)
    if any(q.topic_id not in catalog for q in body.questions):    # also blocks topic ids from someone else's subject
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Some questions point to a topic that isn't in this subject.")

    doc = UploadedDocument(
        user_id=user.id, subject_id=subject.id, doc_type=DocType.pyq, filename=body.filename,
        storage_path="", status=DocStatus.parsed, year=body.year,   # the file itself isn't kept, only the matches
    )
    db.add(doc)
    await db.flush()                                                # get doc.id
    db.add_all(PyqMatch(topic_id=q.topic_id, document_id=doc.id, question_text=q.question, year=body.year, marks=q.marks or None) for q in body.questions)
    await db.flush()
    await recompute_scores(db, subject.id)
    await db.commit()
    return PyqDocumentRead(id=doc.id, filename=doc.filename, year=doc.year, questions=len(body.questions), created_at=doc.created_at)


@router.get("", response_model=list[PyqDocumentRead])
async def list_papers(subject_id: int, db: DbSession, user: CurrentUser) -> list[PyqDocumentRead]:
    subject = await get_owned_subject(db, user, subject_id)
    docs = await db.scalars(
        select(UploadedDocument).where(UploadedDocument.subject_id == subject.id, UploadedDocument.doc_type == DocType.pyq).order_by(UploadedDocument.id.desc())
    )
    counts = await question_counts(db, subject)
    return [PyqDocumentRead(id=d.id, filename=d.filename, year=d.year, questions=counts.get(d.id, 0), created_at=d.created_at) for d in docs]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_paper(subject_id: int, document_id: int, db: DbSession, user: CurrentUser) -> Response:
    """Remove a paper (a mistaken upload, say). The weights are recalculated without it."""
    subject = await get_owned_subject(db, user, subject_id)
    doc = await db.scalar(
        select(UploadedDocument).where(UploadedDocument.id == document_id, UploadedDocument.subject_id == subject.id, UploadedDocument.doc_type == DocType.pyq)
    )
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Paper not found")
    await db.delete(doc)          # its matches go with it (ON DELETE CASCADE)
    await db.flush()
    await recompute_scores(db, subject.id)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
