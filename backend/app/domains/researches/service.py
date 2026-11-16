
from sqlalchemy.orm import Session

from app.domains.researches.repository import ResearchRepository
from app.domains.researches.research import Research
from app.domains.researches.schemas import (
    ResearchCreate,
    ResearchStatus,
    ResearchUpdate,
)


class ResearchNotFoundError(Exception):
    """Raised when a research does not exist or is not accessible."""


class ProjectNotFoundError(Exception):
    """Raised when a project does not exist or is not owned by the user."""


class InvalidResearchStatusTransitionError(Exception):
    """Raised when a research status transition is not allowed."""


class ResearchService:
    ALLOWED_TRANSITIONS = {
        ResearchStatus.PENDING: {
            ResearchStatus.PENDING,
            ResearchStatus.PROCESSING,
            ResearchStatus.FAILED,
        },
        ResearchStatus.PROCESSING: {
            ResearchStatus.PROCESSING,
            ResearchStatus.COMPLETED,
            ResearchStatus.FAILED,
        },
        ResearchStatus.COMPLETED: {
            ResearchStatus.COMPLETED,
        },
        ResearchStatus.FAILED: {
            ResearchStatus.FAILED,
            ResearchStatus.PENDING,
            ResearchStatus.PROCESSING,
        },
    }

    def __init__(self, db: Session):
        self.db = db
        self.repository = ResearchRepository(db)

    def create(
        self,
        data: ResearchCreate,
        user_id: int,
    ) -> Research:
        try:
            research = self.repository.create(
                project_id=data.project_id,
                user_id=user_id,
                query=data.query,
            )

            if research is None:
                raise ProjectNotFoundError(
                    "Project not found."
                )

            self.db.commit()
            self.db.refresh(research)

            return research

        except Exception:
            self.db.rollback()
            raise

    def get_by_id(
        self,
        research_id: int,
        user_id: int,
    ) -> Research:
        research = self.repository.get_by_id(
            research_id=research_id,
            user_id=user_id,
        )

        if research is None:
            raise ResearchNotFoundError(
                "Research not found."
            )

        return research

    def get_by_project_id(
        self,
        project_id: int,
        user_id: int,
    ) -> list[Research]:
        return self.repository.get_by_project_id(
            project_id=project_id,
            user_id=user_id,
        )

    def update(
        self,
        research_id: int,
        data: ResearchUpdate,
        user_id: int,
    ) -> Research:
        try:
            research = self.get_by_id(
                research_id=research_id,
                user_id=user_id,
            )

            fields_set = data.model_fields_set

            new_result = (
                data.result
                if "result" in fields_set
                else research.result
            )

            new_status = (
                data.status.value
                if data.status is not None
                else research.status
            )

            if "status" in fields_set and data.status is None:
                raise ValueError("Research status cannot be null.")

            current_status = ResearchStatus(research.status)
            target_status = ResearchStatus(new_status)

            if target_status not in self.ALLOWED_TRANSITIONS[current_status]:
                raise InvalidResearchStatusTransitionError(
                    f"Cannot transition research from "
                    f"'{current_status.value}' to "
                    f"'{target_status.value}'."
                )

            self.repository.update(
                research,
                result=new_result,
                status=target_status.value,
            )

            self.db.commit()
            self.db.refresh(research)

            return research

        except Exception:
            self.db.rollback()
            raise

    def delete(
        self,
        research_id: int,
        user_id: int,
    ) -> None:
        try:
            research = self.get_by_id(
                research_id=research_id,
                user_id=user_id,
            )

            self.repository.delete(research)
            self.db.commit()

        except Exception:
            self.db.rollback()
            raise
