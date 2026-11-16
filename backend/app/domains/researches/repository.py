
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.projects.project import Project
from app.domains.researches.research import Research


class ResearchRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        *,
        project_id: int,
        user_id: int,
        query: str,
    ) -> Research | None:
        project = self.db.scalar(
            select(Project).where(
                Project.id == project_id,
                Project.user_id == user_id,
            )
        )

        if project is None:
            return None

        research = Research(
            project_id=project_id,
            query=query,
        )

        self.db.add(research)
        self.db.flush()
        self.db.refresh(research)

        return research

    def get_by_id(
        self,
        research_id: int,
        user_id: int,
    ) -> Research | None:
        statement = (
            select(Research)
            .join(Research.project)
            .where(
                Research.id == research_id,
                Project.user_id == user_id,
            )
        )

        return self.db.scalar(statement)

    def get_by_project_id(
        self,
        project_id: int,
        user_id: int,
    ) -> list[Research]:
        statement = (
            select(Research)
            .join(Research.project)
            .where(
                Research.project_id == project_id,
                Project.user_id == user_id,
            )
            .order_by(
                Research.created_at.desc(),
                Research.id.desc(),
            )
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        research: Research,
        *,
        result: str | None,
        status: str,
    ) -> Research:
        research.result = result
        research.status = status

        self.db.flush()
        self.db.refresh(research)

        return research

    def delete(self, research: Research) -> None:
        self.db.delete(research)
        self.db.flush()
