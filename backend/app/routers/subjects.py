from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession
from app.models import Subject
from app.schemas.subject import SubjectCreate, SubjectRead, SubjectUpdate

router = APIRouter(prefix="/subjects", tags=["subjects"])


async def get_owned_subject(db: DbSession, user: CurrentUser, subject_id: int) -> Subject:
    """Fetch a subject ONLY if it belongs to this user.

    Filtering on user_id in the query is the ownership rule. If the subject exists but
    belongs to someone else we return the same 404 as "doesn't exist", so nobody can
    discover other users' IDs by probing.
    """
    subject = await db.scalar(select(Subject).where(Subject.id == subject_id, Subject.user_id == user.id))
    if subject is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Subject not found")
    return subject


@router.post("", response_model=SubjectRead, status_code=status.HTTP_201_CREATED)
async def create_subject(body: SubjectCreate, db: DbSession, user: CurrentUser) -> Subject:
    # user_id comes from the verified token, never from the request body.
    subject = Subject(user_id=user.id, **body.model_dump())
    db.add(subject)
    await db.commit()
    return subject


@router.get("", response_model=list[SubjectRead])
async def list_subjects(db: DbSession, user: CurrentUser) -> list[Subject]:
    result = await db.scalars(select(Subject).where(Subject.user_id == user.id).order_by(Subject.id))
    return list(result)


@router.get("/{subject_id}", response_model=SubjectRead)
async def get_subject(subject_id: int, db: DbSession, user: CurrentUser) -> Subject:
    return await get_owned_subject(db, user, subject_id)


@router.patch("/{subject_id}", response_model=SubjectRead)
async def update_subject(subject_id: int, body: SubjectUpdate, db: DbSession, user: CurrentUser) -> Subject:
    subject = await get_owned_subject(db, user, subject_id)
    # exclude_unset: only fields the client actually sent (so exam_date can be set to null on purpose).
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(subject, field, value)
    await db.commit()
    return subject


@router.delete("/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subject(subject_id: int, db: DbSession, user: CurrentUser) -> Response:
    subject = await get_owned_subject(db, user, subject_id)
    await db.delete(subject)  # DB cascades to units, topics, documents, sessions
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
