
import uuid

import pytest

from app.domains.projects.project import Project
from app.domains.researches.repository import ResearchRepository
from app.domains.researches.research import Research
from app.users.user import User

from sqlalchemy import update

from datetime import datetime, timedelta, timezone

@pytest.fixture
def clean_research_queue(db_session):
    db_session.execute(
        update(Research)
        .where(Research.status == "pending")
        .values(status="completed")
    )
    db_session.flush()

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
    return ResearchRepository(db_session)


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
    result=None,
    status="pending",
    attempts=0,
    started_at=None,
    error_message=None,
):
    research = Research(
        project_id=project_id,
        query=query,
        result=result,
        status=status,
        attempts=attempts,
        started_at=started_at,
        error_message=error_message,
    )
    db_session.add(research)
    db_session.flush()
    return research


class TestResearchRepositoryCreation:

    def test_create_research(self, db_session, repository, project_owner):
        project = make_project(db_session, project_owner.id)

        research = repository.create(
            project_id=project.id,
            user_id=project_owner.id,
            query="Who is Arthas Menethil?",
        )

        assert research is not None
        assert research.id is not None
        assert research.project_id == project.id
        assert research.query == "Who is Arthas Menethil?"
        assert research.result is None
        assert research.status == "pending"

    def test_create_research_with_project_owned_by_another_user(
        self,
        repository,
        project_owner,
        another_user,
        db_session,
    ):
        project = make_project(db_session, project_owner.id)

        research = repository.create(
            project_id=project.id,
            user_id=another_user.id,
            query="Unauthorized research",
        )

        assert research is None

    def test_create_research_with_nonexistent_project(
        self,
        repository,
        project_owner,
    ):
        research = repository.create(
            project_id=999999,
            user_id=project_owner.id,
            query="Research without project",
        )

        assert research is None


class TestResearchRepositoryRetrieval:

    def test_get_by_id(self, db_session, repository, project_owner):
        project = make_project(db_session, project_owner.id)
        created = make_research(db_session, project.id)

        research = repository.get_by_id(
            research_id=created.id,
            user_id=project_owner.id,
        )

        assert research is not None
        assert research.id == created.id

    def test_get_by_id_with_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
    ):
        project = make_project(db_session, project_owner.id)
        created = make_research(db_session, project.id)

        research = repository.get_by_id(
            research_id=created.id,
            user_id=another_user.id,
        )

        assert research is None

    def test_get_by_id_with_nonexistent_id(
        self,
        repository,
        project_owner,
    ):
        research = repository.get_by_id(
            research_id=999999,
            user_id=project_owner.id,
        )

        assert research is None

    def test_get_by_project_id(self, db_session, repository, project_owner):
        project = make_project(db_session, project_owner.id)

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

        researches = repository.get_by_project_id(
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
        repository,
        project_owner,
        another_user,
    ):
        project = make_project(db_session, project_owner.id)
        make_research(db_session, project.id)

        researches = repository.get_by_project_id(
            project_id=project.id,
            user_id=another_user.id,
        )

        assert researches == []

    def test_get_by_project_id_without_researches(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)

        researches = repository.get_by_project_id(
            project_id=project.id,
            user_id=project_owner.id,
        )

        assert researches == []


class TestResearchRepositoryUpdate:

    def test_update_research(self, db_session, repository, project_owner):
        project = make_project(db_session, project_owner.id)
        research = make_research(db_session, project.id)

        updated = repository.update(
            research,
            result="Arthas was the prince of Lordaeron.",
            status="completed",
        )

        assert updated.result == "Arthas was the prince of Lordaeron."
        assert updated.status == "completed"

    def test_update_research_with_null_result(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        research = make_research(
            db_session,
            project.id,
            result="Previous result",
            status="completed",
        )

        updated = repository.update(
            research,
            result=None,
            status="completed",
        )

        assert updated.result is None
        assert updated.status == "completed"


class TestResearchRepositoryDeletion:

    def test_delete_research(self, db_session, repository, project_owner):
        project = make_project(db_session, project_owner.id)
        research = make_research(db_session, project.id)
        research_id = research.id

        repository.delete(research)

        assert db_session.get(Research, research_id) is None


class TestResearchRepositorySessionBehavior:

    def test_repository_does_not_commit(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)

        repository.create(
            project_id=project.id,
            user_id=project_owner.id,
            query="Test query",
        )

        assert db_session.in_transaction()

class TestResearchRepositoryClaim:

    def test_claim_next_pending(
        self,
        db_session,
        repository,
        project_owner,
        clean_research_queue,
    ):
        project = make_project(db_session, project_owner.id)

        research = make_research(
            db_session,
            project.id,
            error_message="Previous error",
        )

        claimed = repository.claim_next_pending()

        assert claimed is not None
        assert claimed.id == research.id
        assert claimed.status == "processing"
        assert claimed.attempts == 1
        assert claimed.started_at is not None
        assert claimed.error_message is None

    def test_claim_next_pending_returns_oldest(
        self,
        db_session,
        repository,
        project_owner,
        clean_research_queue,
    ):
        project = make_project(db_session, project_owner.id)

        first = make_research(db_session, project.id)
        second = make_research(db_session, project.id)

        claimed = repository.claim_next_pending()

        assert claimed is not None
        assert claimed.id == first.id
        assert claimed.id != second.id

    def test_claim_next_pending_returns_none_when_queue_is_empty(
        self,
        repository,
        clean_research_queue,
    ):
        claimed = repository.claim_next_pending()

        assert claimed is None

    def test_claim_next_pending_ignores_processing_researches(
        self,
        db_session,
        repository,
        project_owner,
        clean_research_queue,
    ):
        project = make_project(db_session, project_owner.id)

        processing = make_research(
            db_session,
            project.id,
            status="processing",
            attempts=1,
            started_at=datetime.now(timezone.utc),
        )

        pending = make_research(
            db_session,
            project.id,
        )

        claimed = repository.claim_next_pending()

        assert claimed is not None
        assert claimed.id == pending.id
        assert claimed.id != processing.id

class TestResearchRepositoryRecovery:

    def test_recover_stale_research_returns_to_pending(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)

        old_started_at = datetime.now(timezone.utc) - timedelta(
            hours=1
        )

        research = make_research(
            db_session,
            project.id,
            status="processing",
            attempts=1,
            started_at=old_started_at,
        )

        recovered = repository.recover_stale_researches(
            timeout_seconds=300,
            max_attempts=3,
        )

        assert recovered == 1
        assert research.status == "pending"
        assert research.started_at is None
        assert research.error_message is not None

    def test_recover_stale_research_marks_failed_at_max_attempts(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)

        old_started_at = datetime.now(timezone.utc) - timedelta(
            hours=1
        )

        research = make_research(
            db_session,
            project.id,
            status="processing",
            attempts=3,
            started_at=old_started_at,
        )

        recovered = repository.recover_stale_researches(
            timeout_seconds=300,
            max_attempts=3,
        )

        assert recovered == 1
        assert research.status == "failed"
        assert research.started_at is None
        assert research.error_message is not None

    def test_recover_stale_research_ignores_recent_processing(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)

        research = make_research(
            db_session,
            project.id,
            status="processing",
            attempts=1,
            started_at=datetime.now(timezone.utc),
        )

        recovered = repository.recover_stale_researches(
            timeout_seconds=300,
            max_attempts=3,
        )

        assert recovered == 0
        assert research.status == "processing"

    def test_recover_stale_research_returns_zero_when_none_exist(
        self,
        repository,
    ):
        recovered = repository.recover_stale_researches(
            timeout_seconds=300,
            max_attempts=3,
        )

        assert recovered == 0

    @pytest.mark.parametrize(
        "timeout_seconds,max_attempts",
        [
            (0, 3),
            (-1, 3),
            (300, 0),
            (300, -1),
        ],
    )
    def test_recover_stale_research_validates_arguments(
        self,
        repository,
        timeout_seconds,
        max_attempts,
    ):
        with pytest.raises(ValueError):
            repository.recover_stale_researches(
                timeout_seconds=timeout_seconds,
                max_attempts=max_attempts,
            )
