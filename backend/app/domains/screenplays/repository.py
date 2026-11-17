
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.ideas.idea import Idea
from app.domains.projects.project import Project
from app.domains.screenplays.screenplay import Screenplay


class ScreenplayRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        *,
        project_id: int,
        idea_id: int,
        user_id: int,
        section_index: int,
        section_title: str,
        title: str,
        content: dict[str, Any],
    ) -> Screenplay | None:
        project = self.db.scalar(
            select(Project).where(
                Project.id == project_id,
                Project.user_id == user_id,
            )
        )

        if project is None:
            return None

        idea = self.db.scalar(
            select(Idea)
            .join(Idea.project)
            .where(
                Idea.id == idea_id,
                Idea.project_id == project_id,
                Project.user_id == user_id,
            )
        )

        if idea is None:
            return None

        screenplay = Screenplay(
            project_id=project_id,
            idea_id=idea_id,
            section_index=section_index,
            section_title=section_title,
            title=title,
            content=content,
        )

        self.db.add(screenplay)
        self.db.flush()
        self.db.refresh(screenplay)

        return screenplay

    def get_by_id(
        self,
        screenplay_id: int,
        user_id: int,
    ) -> Screenplay | None:
        statement = (
            select(Screenplay)
            .join(Screenplay.project)
            .where(
                Screenplay.id == screenplay_id,
                Project.user_id == user_id,
            )
        )

        return self.db.scalar(statement)

    def get_by_project_id(
        self,
        project_id: int,
        user_id: int,
    ) -> list[Screenplay]:
        statement = (
            select(Screenplay)
            .join(Screenplay.project)
            .where(
                Screenplay.project_id == project_id,
                Project.user_id == user_id,
            )
            .order_by(
                Screenplay.created_at.desc(),
                Screenplay.id.desc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def get_by_idea_id(
        self,
        idea_id: int,
        user_id: int,
    ) -> list[Screenplay]:
        statement = (
            select(Screenplay)
            .join(Screenplay.project)
            .where(
                Screenplay.idea_id == idea_id,
                Project.user_id == user_id,
            )
            .order_by(
                Screenplay.section_index.asc(),
                Screenplay.created_at.desc(),
                Screenplay.id.desc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        screenplay: Screenplay,
        *,
        title: str | None = None,
        content: dict[str, Any] | None = None,
        status: str | None = None,
    ) -> Screenplay:
        if title is not None:
            screenplay.title = title

        if content is not None:
            screenplay.content = content

        if status is not None:
            screenplay.status = status

        self.db.flush()
        self.db.refresh(screenplay)

        return screenplay

    def delete(self, screenplay: Screenplay) -> None:
        self.db.delete(screenplay)
        self.db.flush()
