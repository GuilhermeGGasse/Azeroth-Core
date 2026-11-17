
import uuid

import pytest

from app.domains.ideas.idea import Idea
from app.domains.ideas.repository import IdeaRepository
from app.domains.projects.project import Project
from app.domains.researches.research import Research
from app.users.user import User


@pytest.fixture
def project_owner(db_session):
    user = User(
        email=f"owner-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Project Owner",
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def another_user(db_session):
    user = User(
        email=f"another-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Another User",
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def repository(db_session):
    return IdeaRepository(db_session)


@pytest.fixture
def sections():
    return [
        {
            "title": "Introduction",
            "summary": "Introduces the historical context.",
        },
        {
            "title": "The Fall of Lordaeron",
            "summary": "Explains the events leading to the kingdom's fall.",
        },
        {
            "title": "Conclusion",
            "summary": "Summarizes the historical consequences.",
        },
    ]


def make_project(db_session, user_id, name="Test Project"):
    project = Project(
        name=name,
        user_id=user_id,
    )
    db_session.add(project)
    db_session.flush()
    return project


def make_research(
    db_session,
    project_id,
    query="Test research query",
    result="Test research result",
    status="completed",
):
    research = Research(
        project_id=project_id,
        query=query,
        result=result,
        status=status,
    )
    db_session.add(research)
    db_session.flush()
    return research


def make_idea(
    db_session,
    project_id,
    research_id=None,
    title="Test Idea",
    sections=None,
):
    idea = Idea(
        project_id=project_id,
        research_id=research_id,
        title=title,
        description="An explanatory video about Warcraft lore.",
        duration_minutes=10,
        editorial_rationale="A relevant historical topic.",
        generation_source=(
            "research_based" if research_id is not None else "project_based"
        ),
        status="generated",
        sections=sections or [],
    )
    db_session.add(idea)
    db_session.flush()
    return idea


class TestIdeaRepositoryCreation:

    def test_create_idea(
        self,
        db_session,
        repository,
        project_owner,
        sections,
    ):
        project = make_project(db_session, project_owner.id)

        idea = repository.create(
            project_id=project.id,
            research_id=None,
            user_id=project_owner.id,
            title="The Fall of Lordaeron",
            description="An explanatory video about Lordaeron.",
            duration_minutes=30,
            editorial_rationale="A relevant historical topic.",
            generation_source="project_based",
            sections=sections,
        )

        assert idea is not None
        assert idea.id is not None
        assert idea.project_id == project.id
        assert idea.research_id is None
        assert idea.title == "The Fall of Lordaeron"
        assert idea.duration_minutes == 30
        assert idea.generation_source == "project_based"
        assert idea.status == "generated"
        assert idea.sections == sections

    def test_create_idea_with_research(
        self,
        db_session,
        repository,
        project_owner,
        sections,
    ):
        project = make_project(db_session, project_owner.id)
        research = make_research(db_session, project.id)

        idea = repository.create(
            project_id=project.id,
            research_id=research.id,
            user_id=project_owner.id,
            title="The Fall of Lordaeron",
            description="An explanatory video about Lordaeron.",
            duration_minutes=30,
            editorial_rationale="A relevant historical topic.",
            generation_source="research_based",
            sections=sections,
        )

        assert idea is not None
        assert idea.research_id == research.id
        assert idea.generation_source == "research_based"
        assert idea.sections == sections

    def test_create_idea_with_project_owned_by_another_user(
        self,
        repository,
        project_owner,
        another_user,
        db_session,
        sections,
    ):
        project = make_project(db_session, project_owner.id)

        idea = repository.create(
            project_id=project.id,
            research_id=None,
            user_id=another_user.id,
            title="Unauthorized Idea",
            description="Unauthorized description.",
            duration_minutes=10,
            editorial_rationale="Unauthorized rationale.",
            generation_source="project_based",
            sections=sections,
        )

        assert idea is None

    def test_create_idea_with_nonexistent_project(
        self,
        repository,
        project_owner,
        sections,
    ):
        idea = repository.create(
            project_id=999999,
            research_id=None,
            user_id=project_owner.id,
            title="Idea without project",
            description="Description.",
            duration_minutes=10,
            editorial_rationale="Rationale.",
            generation_source="project_based",
            sections=sections,
        )

        assert idea is None

    def test_create_idea_with_research_from_another_project(
        self,
        db_session,
        repository,
        project_owner,
        sections,
    ):
        first_project = make_project(
            db_session,
            project_owner.id,
            name="First Project",
        )
        second_project = make_project(
            db_session,
            project_owner.id,
            name="Second Project",
        )
        research = make_research(db_session, second_project.id)

        idea = repository.create(
            project_id=first_project.id,
            research_id=research.id,
            user_id=project_owner.id,
            title="Invalid Research Idea",
            description="Description.",
            duration_minutes=10,
            editorial_rationale="Rationale.",
            generation_source="research_based",
            sections=sections,
        )

        assert idea is None

    def test_create_idea_with_research_owned_by_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
        sections,
    ):
        project = make_project(db_session, project_owner.id)
        research = make_research(db_session, project.id)

        idea = repository.create(
            project_id=project.id,
            research_id=research.id,
            user_id=another_user.id,
            title="Unauthorized Research Idea",
            description="Description.",
            duration_minutes=10,
            editorial_rationale="Rationale.",
            generation_source="research_based",
            sections=sections,
        )

        assert idea is None


class TestIdeaRepositoryRetrieval:

    def test_get_by_id(
        self,
        db_session,
        repository,
        project_owner,
        sections,
    ):
        project = make_project(db_session, project_owner.id)
        created = make_idea(
            db_session,
            project.id,
            sections=sections,
        )

        idea = repository.get_by_id(
            idea_id=created.id,
            user_id=project_owner.id,
        )

        assert idea is not None
        assert idea.id == created.id
        assert idea.sections == sections

    def test_get_by_id_with_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
    ):
        project = make_project(db_session, project_owner.id)
        created = make_idea(db_session, project.id)

        idea = repository.get_by_id(
            idea_id=created.id,
            user_id=another_user.id,
        )

        assert idea is None

    def test_get_by_id_with_nonexistent_id(
        self,
        repository,
        project_owner,
    ):
        idea = repository.get_by_id(
            idea_id=999999,
            user_id=project_owner.id,
        )

        assert idea is None

    def test_get_by_project_id(
        self,
        db_session,
        repository,
        project_owner,
        sections,
    ):
        project = make_project(db_session, project_owner.id)

        first = make_idea(
            db_session,
            project.id,
            title="First Idea",
            sections=sections,
        )
        second = make_idea(
            db_session,
            project.id,
            title="Second Idea",
            sections=sections,
        )

        ideas = repository.get_by_project_id(
            project_id=project.id,
            user_id=project_owner.id,
        )

        assert len(ideas) == 2
        assert {idea.id for idea in ideas} == {
            first.id,
            second.id,
        }
        assert all(idea.sections == sections for idea in ideas)

    def test_get_by_project_id_with_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
    ):
        project = make_project(db_session, project_owner.id)
        make_idea(db_session, project.id)

        ideas = repository.get_by_project_id(
            project_id=project.id,
            user_id=another_user.id,
        )

        assert ideas == []

    def test_get_by_project_id_without_ideas(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)

        ideas = repository.get_by_project_id(
            project_id=project.id,
            user_id=project_owner.id,
        )

        assert ideas == []


class TestIdeaRepositoryUpdate:

    def test_update_idea(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)

        updated = repository.update(
            idea,
            title="Updated Idea",
            description="Updated description.",
            duration_minutes=30,
            editorial_rationale="Updated rationale.",
            status="saved",
        )

        assert updated.title == "Updated Idea"
        assert updated.description == "Updated description."
        assert updated.duration_minutes == 30
        assert updated.editorial_rationale == "Updated rationale."
        assert updated.status == "saved"

    def test_update_idea_without_changing_sections(
        self,
        db_session,
        repository,
        project_owner,
        sections,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(
            db_session,
            project.id,
            sections=sections,
        )

        updated = repository.update(
            idea,
            title="Updated Title",
        )

        assert updated.title == "Updated Title"
        assert updated.sections == sections


class TestIdeaRepositoryDeletion:

    def test_delete_idea(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        idea_id = idea.id

        repository.delete(idea)

        assert db_session.get(Idea, idea_id) is None


class TestIdeaRepositorySessionBehavior:

    def test_repository_does_not_commit(
        self,
        db_session,
        repository,
        project_owner,
        sections,
    ):
        project = make_project(db_session, project_owner.id)

        repository.create(
            project_id=project.id,
            research_id=None,
            user_id=project_owner.id,
            title="Test Idea",
            description="Test description.",
            duration_minutes=10,
            editorial_rationale="Test rationale.",
            generation_source="project_based",
            sections=sections,
        )

        assert db_session.in_transaction()
