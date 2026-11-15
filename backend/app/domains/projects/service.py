
from sqlalchemy.orm import Session

from app.domains.projects.project import Project
from app.domains.projects.repository import ProjectRepository
from app.domains.projects.schemas import ProjectCreate, ProjectUpdate


class ProjectNotFoundError(Exception):
    """Raised when a project does not exist or does not belong to the user."""


class ProjectService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = ProjectRepository(db)

    def create(
        self,
        data: ProjectCreate,
        user_id: int,
    ) -> Project:
        try:
            project = self.repository.create(
                name=data.name,
                user_id=user_id,
            )

            self.db.commit()
            self.db.refresh(project)

            return project

        except Exception:
            self.db.rollback()
            raise

    def get_all(self, user_id: int) -> list[Project]:
        return self.repository.get_all_by_user(user_id)

    def get_by_id(
        self,
        project_id: int,
        user_id: int,
    ) -> Project:
        project = self.repository.get_by_id(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise ProjectNotFoundError("Project not found.")

        return project

    def update(
        self,
        project_id: int,
        data: ProjectUpdate,
        user_id: int,
    ) -> Project:
        try:
            project = self.get_by_id(project_id, user_id)

            self.repository.update(
                project,
                name=data.name,
            )

            self.db.commit()
            self.db.refresh(project)

            return project

        except Exception:
            self.db.rollback()
            raise

    def delete(
        self,
        project_id: int,
        user_id: int,
    ) -> None:
        try:
            project = self.get_by_id(project_id, user_id)

            self.repository.delete(project)
            self.db.commit()

        except Exception:
            self.db.rollback()
            raise
