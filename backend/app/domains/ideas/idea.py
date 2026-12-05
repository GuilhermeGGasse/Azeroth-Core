from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


if TYPE_CHECKING:
    from app.domains.projects.project import Project
    from app.domains.researches.research import Research
    from app.domains.screenplays.screenplay import Screenplay


class Idea(Base):
    __tablename__ = "ideas"

    __table_args__ = (
        CheckConstraint(
            "status IN ('generated', 'saved', 'discarded')",
            name="ck_ideas_status",
        ),
        CheckConstraint(
            "generation_source IN ('research_based', 'project_based')",
            name="ck_ideas_generation_source",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(),
        primary_key=True,
    )

    project_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    research_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("researches.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    editorial_rationale: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    sections: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )

    generation_source: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="generated",
        server_default=text("'generated'"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    project: Mapped["Project"] = relationship(
        back_populates="ideas",
    )

    research: Mapped["Research | None"] = relationship(
        back_populates="ideas",
    )
    screenplays: Mapped[list["Screenplay"]] = relationship(
        back_populates="idea",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )