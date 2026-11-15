
from unittest.mock import patch
import uuid

import pytest

from app.users.user import User
from app.domains.projects.project import Project
from app.domains.projects.schemas import ProjectCreate, ProjectUpdate
from app.domains.projects.service import (
    ProjectService,
    ProjectNotFoundError,
)


# ----------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------


@pytest.fixture
def project_owner(db_session):
    user = User(
        email=f"project-owner-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Project Owner",
    )

    db_session.add(user)
    db_session.flush()

    return user


@pytest.fixture
def another_user(db_session):
    user = User(
        email=f"another-user-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Another User",
    )

    db_session.add(user)
    db_session.flush()

    return user


@pytest.fixture
def service(db_session):
    return ProjectService(db_session)


@pytest.fixture
def project(db_session, project_owner):
    project = Project(
        name="Test Project",
        user_id=project_owner.id,
    )

    db_session.add(project)
    db_session.flush()

    return project


# ----------------------------------------------------------------------
# Creation
# ----------------------------------------------------------------------


def test_creates_project(service, project_owner):
    data = ProjectCreate(name="New Project")

    project = service.create(
        data=data,
        user_id=project_owner.id,
    )

    assert isinstance(project, Project)
    assert project.id is not None
    assert project.name == "New Project"
    assert project.user_id == project_owner.id


def test_create_commits_transaction(service, db_session, project_owner):
    data = ProjectCreate(name="New Project")

    with patch.object(db_session, "commit") as commit_mock:
        service.create(
            data=data,
            user_id=project_owner.id,
        )

    commit_mock.assert_called_once()


def test_create_rolls_back_when_repository_fails(
    service,
    db_session,
    project_owner,
    monkeypatch,
):
    def fail_create(**kwargs):
        raise RuntimeError("Database error")

    monkeypatch.setattr(
        service.repository,
        "create",
        fail_create,
    )

    with patch.object(db_session, "rollback") as rollback_mock:
        with pytest.raises(RuntimeError, match="Database error"):
            service.create(
                data=ProjectCreate(name="New Project"),
                user_id=project_owner.id,
            )

    rollback_mock.assert_called_once()


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


def test_gets_all_projects_by_user(
    service,
    db_session,
    project_owner,
):
    first = Project(name="First Project", user_id=project_owner.id)
    second = Project(name="Second Project", user_id=project_owner.id)

    db_session.add_all([first, second])
    db_session.flush()

    result = service.get_all(project_owner.id)

    assert len(result) == 2
    assert result == [second, first]


def test_get_all_returns_empty_list_when_user_has_no_projects(
    service,
    project_owner,
):
    result = service.get_all(project_owner.id)

    assert result == []


def test_gets_project_by_id(service, project, project_owner):
    result = service.get_by_id(
        project_id=project.id,
        user_id=project_owner.id,
    )

    assert result is project


def test_get_by_id_raises_when_project_does_not_exist(
    service,
    project_owner,
):
    with pytest.raises(ProjectNotFoundError, match="Project not found"):
        service.get_by_id(
            project_id=999999999,
            user_id=project_owner.id,
        )


def test_get_by_id_rejects_another_users_project(
    service,
    project,
    another_user,
):
    with pytest.raises(ProjectNotFoundError, match="Project not found"):
        service.get_by_id(
            project_id=project.id,
            user_id=another_user.id,
        )


# ----------------------------------------------------------------------
# Update
# ----------------------------------------------------------------------


def test_updates_project(service, project, project_owner):
    updated = service.update(
        project_id=project.id,
        data=ProjectUpdate(name="Updated Project"),
        user_id=project_owner.id,
    )

    assert updated is project
    assert project.name == "Updated Project"


def test_update_commits_transaction(
    service,
    db_session,
    project,
    project_owner,
):
    with patch.object(db_session, "commit") as commit_mock:
        service.update(
            project_id=project.id,
            data=ProjectUpdate(name="Updated Project"),
            user_id=project_owner.id,
        )

    commit_mock.assert_called_once()


def test_update_rolls_back_when_project_is_not_found(
    service,
    db_session,
    project_owner,
):
    with patch.object(db_session, "rollback") as rollback_mock:
        with pytest.raises(ProjectNotFoundError):
            service.update(
                project_id=999999999,
                data=ProjectUpdate(name="Updated Project"),
                user_id=project_owner.id,
            )

    rollback_mock.assert_called_once()


# ----------------------------------------------------------------------
# Deletion
# ----------------------------------------------------------------------


def test_deletes_project(
    service,
    db_session,
    project,
    project_owner,
):
    project_id = project.id

    result = service.delete(
        project_id=project_id,
        user_id=project_owner.id,
    )

    assert result is None
    assert db_session.get(Project, project_id) is None


def test_delete_commits_transaction(
    service,
    db_session,
    project,
    project_owner,
):
    with patch.object(db_session, "commit") as commit_mock:
        service.delete(
            project_id=project.id,
            user_id=project_owner.id,
        )

    commit_mock.assert_called_once()


def test_delete_rolls_back_when_project_is_not_found(
    service,
    db_session,
    project_owner,
):
    with patch.object(db_session, "rollback") as rollback_mock:
        with pytest.raises(ProjectNotFoundError):
            service.delete(
                project_id=999999999,
                user_id=project_owner.id,
            )

    rollback_mock.assert_called_once()
