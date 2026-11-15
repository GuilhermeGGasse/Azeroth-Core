
import uuid

import pytest

from app.users.user import User
from app.domains.projects.project import Project
from app.domains.projects.repository import ProjectRepository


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
def repository(db_session):
    return ProjectRepository(db_session)


def make_project(repository, user_id, name="Test Project"):
    return repository.create(
        name=name,
        user_id=user_id,
    )


# ----------------------------------------------------------------------
# Creation
# ----------------------------------------------------------------------


def test_creates_project(repository, project_owner):
    project = make_project(
        repository,
        project_owner.id,
    )

    assert isinstance(project, Project)
    assert project.id is not None
    assert project.name == "Test Project"
    assert project.user_id == project_owner.id
    assert project.created_at is not None
    assert project.updated_at is not None


def test_persists_project_in_session(
    repository,
    db_session,
    project_owner,
):
    project = make_project(
        repository,
        project_owner.id,
    )

    persisted = db_session.get(Project, project.id)

    assert persisted is not None
    assert persisted.name == project.name
    assert persisted.user_id == project_owner.id


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


def test_gets_project_by_id(repository, project_owner):
    project = make_project(
        repository,
        project_owner.id,
    )

    result = repository.get_by_id(
        project_id=project.id,
        user_id=project_owner.id,
    )

    assert result is project


def test_returns_none_for_unknown_project(repository, project_owner):
    result = repository.get_by_id(
        project_id=999999999,
        user_id=project_owner.id,
    )

    assert result is None


def test_does_not_return_another_users_project(
    repository,
    project_owner,
    another_user,
):
    project = make_project(
        repository,
        project_owner.id,
    )

    result = repository.get_by_id(
        project_id=project.id,
        user_id=another_user.id,
    )

    assert result is None


def test_gets_all_projects_by_user(
    repository,
    project_owner,
):
    first = make_project(
        repository,
        project_owner.id,
        "First Project",
    )

    second = make_project(
        repository,
        project_owner.id,
        "Second Project",
    )

    third = make_project(
        repository,
        project_owner.id,
        "Third Project",
    )

    result = repository.get_all_by_user(project_owner.id)

    assert len(result) == 3
    assert result == [third, second, first]


def test_get_all_returns_only_users_projects(
    repository,
    project_owner,
    another_user,
):
    own_project = make_project(
        repository,
        project_owner.id,
    )

    make_project(
        repository,
        another_user.id,
        "Another User Project",
    )

    result = repository.get_all_by_user(project_owner.id)

    assert len(result) == 1
    assert result[0] is own_project


def test_returns_empty_list_when_user_has_no_projects(
    repository,
    project_owner,
):
    result = repository.get_all_by_user(project_owner.id)

    assert result == []


# ----------------------------------------------------------------------
# Update
# ----------------------------------------------------------------------


def test_updates_project_name(repository, project_owner):
    project = make_project(
        repository,
        project_owner.id,
    )

    updated = repository.update(
        project,
        name="Updated Project",
    )

    assert updated is project
    assert project.name == "Updated Project"


def test_update_persists_changes_in_session(
    repository,
    db_session,
    project_owner,
):
    project = make_project(
        repository,
        project_owner.id,
    )

    repository.update(
        project,
        name="Updated Project",
    )

    persisted = db_session.get(Project, project.id)

    assert persisted.name == "Updated Project"


# ----------------------------------------------------------------------
# Deletion
# ----------------------------------------------------------------------


def test_deletes_project(repository, db_session, project_owner):
    project = make_project(
        repository,
        project_owner.id,
    )

    project_id = project.id

    repository.delete(project)

    assert db_session.get(Project, project_id) is None


# ----------------------------------------------------------------------
# Session behavior
# ----------------------------------------------------------------------


def test_repository_does_not_commit_session(
    repository,
    db_session,
    project_owner,
):
    project = make_project(
        repository,
        project_owner.id,
    )

    assert project in db_session
    assert db_session.in_transaction()
