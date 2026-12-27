# Importing every model here guarantees they are all registered on Base.metadata,
# which is what Alembic inspects when it autogenerates a migration.
from app.models.ai_usage import AiUsage
from app.models.document import UploadedDocument
from app.models.study_session import StudySession, VideoCache
from app.models.subject import Subject
from app.models.topic import PyqMatch, Topic, Unit
from app.models.user import User

__all__ = ["User", "Subject", "UploadedDocument", "Unit", "Topic", "PyqMatch", "StudySession", "VideoCache", "AiUsage"]
