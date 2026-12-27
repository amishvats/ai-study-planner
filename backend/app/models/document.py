from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.enums import DocStatus, DocType


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), index=True)
    # native_enum=False stores plain text + a length limit instead of a Postgres ENUM type.
    # Adding a value later then needs no painful ALTER TYPE migration.
    doc_type: Mapped[DocType] = mapped_column(Enum(DocType, native_enum=False, length=20))
    filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(500))
    status: Mapped[DocStatus] = mapped_column(
        Enum(DocStatus, native_enum=False, length=20), default=DocStatus.pending
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)  # exam year, for PYQs
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    subject: Mapped["Subject"] = relationship(back_populates="documents")


from app.models.subject import Subject  # noqa: E402,F401
