
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.ideas.idea import Idea
from app.domains.projects.project import Project
from app.domains.researches.research import Research


class IdeaRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        *,
        project_id: int,
        research_id: int | None,
        user_id: int,
        title: str,
        description: str,
        duration_minutes: int,
        editorial_rationale: str,
        generation_source: str,
        sections: list[dict[str, str]],
    ) -> Idea | None:
        project = self.db.scalar(
            select(Project).where(
                Project.id == project_id,
                Project.user_id == user_id,
            )
        )

        if project is None:
            return None

        if research_id is not None:
            research = self.db.scalar(
                select(Research)
                .join(Research.project)
                .where(
                    Research.id == research_id,
                    Research.project_id == project_id,
                    Project.user_id == user_id,
                )
            )

            if research is None:
                return None

        idea = Idea(
            project_id=project_id,
            research_id=research_id,
            title=title,
            description=description,
            duration_minutes=duration_minutes,
            editorial_rationale=editorial_rationale,
            generation_source=generation_source,
            sections=sections,
        )

        self.db.add(idea)
        self.db.flush()
        self.db.refresh(idea)

        return idea

    def get_by_id(
        self,
        idea_id: int,
        user_id: int,
    ) -> Idea | None:
        statement = (
            select(Idea)
            .join(Idea.project)
            .where(
                Idea.id == idea_id,
                Project.user_id == user_id,
            )
        )

        return self.db.scalar(statement)

    def get_by_project_id(
        self,
        project_id: int,
        user_id: int,
    ) -> list[Idea]:
        statement = (
            select(Idea)
            .join(Idea.project)
            .where(
                Idea.project_id == project_id,
                Project.user_id == user_id,
            )
            .order_by(
                Idea.created_at.desc(),
                Idea.id.desc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        idea: Idea,
        *,
        title: str | None = None,
        description: str | None = None,
        duration_minutes: int | None = None,
        editorial_rationale: str | None = None,
        status: str | None = None,
    ) -> Idea:
        if title is not None:
            idea.title = title

        if description is not None:
            idea.description = description

        if duration_minutes is not None:
            idea.duration_minutes = duration_minutes

        if editorial_rationale is not None:
            idea.editorial_rationale = editorial_rationale

        if status is not None:
            idea.status = status

        self.db.flush()
        self.db.refresh(idea)

        return idea

    def delete(self, idea: Idea) -> None:
        self.db.delete(idea)
        self.db.flush()
