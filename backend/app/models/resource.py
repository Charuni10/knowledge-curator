from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_model import BaseModel


class Resource(BaseModel):
    """A saved link (blog/YouTube/LinkedIn paste), scoped to the user who saved it.

    Scaffolded now (day 7) so the auth/data-model layer only needs touching once;
    the add/list/study-path/ask endpoints that populate and read this land in day 8.
    """

    __tablename__ = "resources"
    __table_args__ = (UniqueConstraint("user_id", "url", name="uq_resource_user_url"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_points: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON-encoded list[str]
    category: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_new_category: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="resource", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Resource(id={self.id}, url='{self.url}')>"
