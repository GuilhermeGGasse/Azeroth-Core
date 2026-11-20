
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select, func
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

    def claim_next_pending(self) -> Research | None:
        statement = (
            select(Research)
            .where(Research.status == "pending")
            .order_by(
                Research.created_at.asc(),
                Research.id.asc(),
            )
            .limit(1)
            .with_for_update(skip_locked=True)
        )

        research = self.db.scalar(statement)

        if research is None:
            return None

        research.status = "processing"
        research.started_at = func.now()
        research.attempts += 1
        research.error_message = None

        self.db.flush()
        self.db.refresh(research)

        return research

    def recover_stale_researches(
        self,
        *,
        timeout_seconds: int,
        max_attempts: int,
    ) -> int:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than zero")

        if max_attempts <= 0:
            raise ValueError("max_attempts must be greater than zero")

        cutoff = datetime.now(timezone.utc) - timedelta(
            seconds=timeout_seconds
        )

        statement = (
            select(Research)
            .where(
                Research.status == "processing",
                or_(
                    Research.started_at <= cutoff,
                    (
                        Research.started_at.is_(None)
                        & (Research.created_at <= cutoff)
                    ),
                ),
            )
            .order_by(
                Research.created_at.asc(),
                Research.id.asc(),
            )
            .with_for_update(skip_locked=True)
        )

        researches = list(self.db.scalars(statement).all())

        for research in researches:
            research.started_at = None
            research.error_message = (
                "Processing timed out before completion."
            )

            if research.attempts >= max_attempts:
                research.status = "failed"
            else:
                research.status = "pending"

        self.db.flush()

        return len(researches)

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
