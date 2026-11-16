
import uuid

import pytest
from pydantic import ValidationError

from app.domains.projects.project import Project
from app.domains.researches.schemas import (
    ResearchCreate,
    ResearchStatus,
    ResearchUpdate,
)
from app.domains.researches.service import (
    InvalidResearchStatusTransitionError,
    ProjectNotFoundError,
    ResearchNotFoundError,
    ResearchService,
)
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
def project(db_session, project_owner):
    project = Project(
        name="Test Project",
        user_id=project_owner.id,
    )
    db_session.add(project)
    db_session.flush()
    return project


@pytest.fixture
def service(db_session):
    return ResearchService(db_session)


def make_research(
    db_session,
    project_id,
    query="Test research query",
    result=None,
    status="pending",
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


class TestResearchServiceCreation:

    def test_create_research(self, service, project, project_owner):
        data = ResearchCreate(
            project_id=project.id,
            query="Who is Arthas Menethil?",
        )

        research = service.create(data, project_owner.id)

        assert research.id is not None
        assert research.project_id == project.id
        assert research.query == "Who is Arthas Menethil?"
        assert research.result is None
        assert research.status == ResearchStatus.PENDING.value

    def test_create_research_with_another_users_project(
        self,
        service,
        project,
        another_user,
    ):
        data = ResearchCreate(
            project_id=project.id,
            query="Unauthorized research",
        )

        with pytest.raises(ProjectNotFoundError):
            service.create(data, another_user.id)

    def test_create_research_with_nonexistent_project(
        self,
        service,
        project_owner,
    ):
        data = ResearchCreate(
            project_id=999999,
            query="Research without project",
        )

        with pytest.raises(ProjectNotFoundError):
            service.create(data, project_owner.id)


class TestResearchServiceRetrieval:

    def test_get_by_id(self, db_session, service, project, project_owner):
        created = make_research(db_session, project.id)

        research = service.get_by_id(
            research_id=created.id,
            user_id=project_owner.id,
        )

        assert research.id == created.id

    def test_get_by_id_with_another_user(
        self,
        db_session,
        service,
        project,
        another_user,
    ):
        created = make_research(db_session, project.id)

        with pytest.raises(ResearchNotFoundError):
            service.get_by_id(
                research_id=created.id,
                user_id=another_user.id,
            )

    def test_get_by_id_with_nonexistent_id(
        self,
        service,
        project_owner,
    ):
        with pytest.raises(ResearchNotFoundError):
            service.get_by_id(
                research_id=999999,
                user_id=project_owner.id,
            )

    def test_get_by_project_id(
        self,
        db_session,
        service,
        project,
        project_owner,
    ):
        first = make_research(
            db_session,
            project.id,
            query="First research",
        )
        second = make_research(
            db_session,
            project.id,
            query="Second research",
        )

        researches = service.get_by_project_id(
            project_id=project.id,
            user_id=project_owner.id,
        )

        assert len(researches) == 2
        assert {research.id for research in researches} == {
            first.id,
            second.id,
        }

    def test_get_by_project_id_with_another_user(
        self,
        db_session,
        service,
        project,
        another_user,
    ):
        make_research(db_session, project.id)

        researches = service.get_by_project_id(
            project_id=project.id,
            user_id=another_user.id,
        )

        assert researches == []


class TestResearchServiceUpdate:

    def test_update_result_and_status(
        self,
        db_session,
        service,
        project,
        project_owner,
    ):
        research = make_research(db_session, project.id)

        data = ResearchUpdate(
            result="Arthas was the prince of Lordaeron.",
            status=ResearchStatus.PROCESSING,
        )

        updated = service.update(
            research_id=research.id,
            data=data,
            user_id=project_owner.id,
        )

        assert updated.result == "Arthas was the prince of Lordaeron."
        assert updated.status == ResearchStatus.PROCESSING.value

    def test_update_result_preserves_current_status(
        self,
        db_session,
        service,
        project,
        project_owner,
    ):
        research = make_research(
            db_session,
            project.id,
            status="processing",
        )

        data = ResearchUpdate(
            result="Research result",
        )

        updated = service.update(
            research_id=research.id,
            data=data,
            user_id=project_owner.id,
        )

        assert updated.result == "Research result"
        assert updated.status == "processing"

    def test_update_status_preserves_current_result(
        self,
        db_session,
        service,
        project,
        project_owner,
    ):
        research = make_research(
            db_session,
            project.id,
            result="Existing result",
        )

        data = ResearchUpdate(
            status=ResearchStatus.PROCESSING,
        )

        updated = service.update(
            research_id=research.id,
            data=data,
            user_id=project_owner.id,
        )

        assert updated.result == "Existing result"
        assert updated.status == "processing"

    def test_update_result_to_null(
        self,
        db_session,
        service,
        project,
        project_owner,
    ):
        research = make_research(
            db_session,
            project.id,
            result="Existing result",
            status="completed",
        )

        data = ResearchUpdate(result=None)

        updated = service.update(
            research_id=research.id,
            data=data,
            user_id=project_owner.id,
        )

        assert updated.result is None
        assert updated.status == "completed"

    def test_update_with_empty_payload(self):
        with pytest.raises(ValidationError):
            ResearchUpdate()

    def test_update_with_null_status(
        self,
        db_session,
        service,
        project,
        project_owner,
    ):
        research = make_research(db_session, project.id)
        data = ResearchUpdate(status=None)

        with pytest.raises(
            ValueError,
            match="Research status cannot be null",
        ):
            service.update(
                research_id=research.id,
                data=data,
                user_id=project_owner.id,
            )

    def test_update_completed_research_with_invalid_transition(
        self,
        db_session,
        service,
        project,
        project_owner,
    ):
        research = make_research(
            db_session,
            project.id,
            result="Completed result",
            status="completed",
        )

        data = ResearchUpdate(
            status=ResearchStatus.PROCESSING,
        )

        with pytest.raises(InvalidResearchStatusTransitionError):
            service.update(
                research_id=research.id,
                data=data,
                user_id=project_owner.id,
            )

    def test_update_failed_research_to_pending(
        self,
        db_session,
        service,
        project,
        project_owner,
    ):
        research = make_research(
            db_session,
            project.id,
            status="failed",
        )

        data = ResearchUpdate(
            status=ResearchStatus.PENDING,
        )

        updated = service.update(
            research_id=research.id,
            data=data,
            user_id=project_owner.id,
        )

        assert updated.status == "pending"

    def test_update_research_with_another_users_access(
        self,
        db_session,
        service,
        project,
        another_user,
    ):
        research = make_research(db_session, project.id)

        data = ResearchUpdate(
            result="Unauthorized update",
        )

        with pytest.raises(ResearchNotFoundError):
            service.update(
                research_id=research.id,
                data=data,
                user_id=another_user.id,
            )


class TestResearchServiceDeletion:

    def test_delete_research(
        self,
        db_session,
        service,
        project,
        project_owner,
    ):
        research = make_research(db_session, project.id)
        research_id = research.id

        service.delete(
            research_id=research_id,
            user_id=project_owner.id,
        )

        assert db_session.get(Research, research_id) is None

    def test_delete_research_with_another_users_access(
        self,
        db_session,
        service,
        project,
        another_user,
    ):
        research = make_research(db_session, project.id)
        db_session.commit()

        with pytest.raises(ResearchNotFoundError):
            service.delete(
                research_id=research.id,
                user_id=another_user.id,
            )

        assert db_session.get(Research, research.id) is not None


class TestResearchServiceTransactions:

    def test_create_rolls_back_on_error(
        self,
        service,
        project,
        project_owner,
        monkeypatch,
    ):
        data = ResearchCreate(
            project_id=project.id,
            query="Test query",
        )

        def fail_commit():
            raise RuntimeError("Simulated commit failure")

        monkeypatch.setattr(service.db, "commit", fail_commit)

        with pytest.raises(
            RuntimeError,
            match="Simulated commit failure",
        ):
            service.create(data, project_owner.id)

        assert not service.db.in_nested_transaction()

    def test_delete_rolls_back_on_error(
        self,
        db_session,
        service,
        project,
        project_owner,
        monkeypatch,
    ):
        research = make_research(db_session, project.id)
        db_session.commit()
        research_id = research.id

        def fail_commit():
            raise RuntimeError("Simulated commit failure")

        monkeypatch.setattr(service.db, "commit", fail_commit)

        with pytest.raises(
            RuntimeError,
            match="Simulated commit failure",
        ):
            service.delete(research_id, project_owner.id)

        assert db_session.get(Research, research_id) is not None
