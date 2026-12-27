from fastapi import APIRouter
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession, Now
from app.routers.units import get_owned_topic
from app.models import Subject, Unit
from app.schemas.video import TopicVideos
from app.services.videos import videos_for_topic

router = APIRouter(tags=["videos"])


@router.get("/topics/{topic_id}/videos", response_model=TopicVideos)
async def topic_videos(topic_id: int, db: DbSession, user: CurrentUser, now: Now) -> TopicVideos:
    """Suggested videos for one of the student's own topics (cached; falls back to a YouTube search link)."""
    topic = await get_owned_topic(db, user, topic_id)
    subject_name = await db.scalar(
        select(Subject.name).join(Unit, Unit.subject_id == Subject.id).where(Unit.id == topic.unit_id)
    )
    return await videos_for_topic(db, subject_name or "", topic.title, now)
