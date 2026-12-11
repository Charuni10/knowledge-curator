from sqlalchemy import ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_model import BaseModel


class Chunk(BaseModel):
    """A chunk of a resource's content plus its embedding (JSON-encoded list[float])."""

    __tablename__ = "chunks"

    resource_id: Mapped[str] = mapped_column(
        ForeignKey("resources.id"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[str] = mapped_column(Text, nullable=False)  # JSON-encoded list[float]

    resource: Mapped["Resource"] = relationship(back_populates="chunks")  # noqa: F821
