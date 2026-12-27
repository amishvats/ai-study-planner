from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession, Now
from app.models import StudySession
from app.models.enums import SessionStatus
from app.routers.schedule import session_read
from app.schemas.schedule import SessionRead, SessionStatusUpdate
from app.services.streaks import refresh_streak

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.patch("/{session_id}", response_model=SessionRead)
async def update_session(session_id: int, body: SessionStatusUpdate, db: DbSession, user: CurrentUser, now: Now) -> SessionRead:
    if body.status == SessionStatus.missed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "'missed' is set automatically")
    session = (
        await db.scalars(select(StudySession).where(StudySession.id == session_id, StudySession.user_id == user.id))
    ).unique().one_or_none()
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")

    if body.status == SessionStatus.done:
        if session.status != SessionStatus.done:
            session.completed_at = now
    else:
        session.completed_at = None
    session.status = body.status
    await db.flush()
    await refresh_streak(db, user, now)     # recomputed from scratch, so undoing a completion is safe
    await db.commit()
    return session_read(session)
