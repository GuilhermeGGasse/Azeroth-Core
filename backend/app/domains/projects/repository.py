
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.projects.project import Project


class ProjectRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        *,
        name: str,
        user_id: int,
    ) -> Project:
        project = Project(
            name=name,
            user_id=user_id,
        )

        self.db.add(project)
        self.db.flush()
        self.db.refresh(project)

        return project

    def get_by_id(
        self,
        project_id: int,
        user_id: int,
    ) -> Project | None:
        statement = select(Project).where(
            Project.id == project_id,
            Project.user_id == user_id,
        )

        return self.db.scalar(statement)

    def get_all_by_user(
        self,
        user_id: int,
    ) -> list[Project]:
        statement = (
            select(Project)
            .where(Project.user_id == user_id)
            .order_by(Project.created_at.desc(), Project.id.desc())
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        project: Project,
        *,
        name: str,
    ) -> Project:
        project.name = name

        self.db.flush()
        self.db.refresh(project)

        return project

    def delete(self, project: Project) -> None:
        self.db.delete(project)
        self.db.flush()
