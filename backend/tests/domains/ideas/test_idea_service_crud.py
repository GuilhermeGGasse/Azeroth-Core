
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.domains.ideas.schemas import (
    IdeaDurationMinutes,
    IdeaStatus,
    IdeaUpdate,
)
from app.domains.ideas.service import (
    IdeaNotFoundError,
    IdeaService,
)


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def mock_knowledge_retriever():
    return MagicMock()


@pytest.fixture
def mock_context_builder():
    return MagicMock()


@pytest.fixture
def mock_idea_generator():
    return MagicMock()


@pytest.fixture
def idea_service(
    db,
    mock_knowledge_retriever,
    mock_context_builder,
    mock_idea_generator,
):
    service = IdeaService(
        db=db,
        knowledge_retriever=mock_knowledge_retriever,
        context_builder=mock_context_builder,
        idea_generator=mock_idea_generator,
    )

    service.idea_repository = MagicMock()

    return service


@pytest.fixture
def idea():
    return SimpleNamespace(
        id=1,
        project_id=10,
        research_id=None,
        title="Original title",
        description="Original description",
        duration_minutes=10,
        editorial_rationale="Original rationale",
        status="generated",
        generation_source="project_based",
    )


class TestIdeaServiceCRUD:

    # ---------------------------------------------------------
    # GET BY ID
    # ---------------------------------------------------------

    def test_get_by_id_success(
        self,
        idea_service,
        idea,
    ):
        idea_service.idea_repository.get_by_id.return_value = idea

        result = idea_service.get_by_id(
            idea_id=1,
            user_id=100,
        )

        assert result is idea

        idea_service.idea_repository.get_by_id.assert_called_once_with(
            idea_id=1,
            user_id=100,
        )

    def test_get_by_id_rejects_missing_idea(
        self,
        idea_service,
    ):
        idea_service.idea_repository.get_by_id.return_value = None

        with pytest.raises(IdeaNotFoundError):
            idea_service.get_by_id(
                idea_id=999,
                user_id=100,
            )

    def test_get_by_id_rejects_closed_service(
        self,
        idea_service,
    ):
        idea_service._closed = True

        with pytest.raises(RuntimeError):
            idea_service.get_by_id(
                idea_id=1,
                user_id=100,
            )

        idea_service.idea_repository.get_by_id.assert_not_called()

    # ---------------------------------------------------------
    # GET BY PROJECT ID
    # ---------------------------------------------------------

    def test_get_by_project_id_success(
        self,
        idea_service,
        idea,
    ):
        expected = [idea]
        idea_service.idea_repository.get_by_project_id.return_value = expected

        result = idea_service.get_by_project_id(
            project_id=10,
            user_id=100,
        )

        assert result == expected

        idea_service.idea_repository.get_by_project_id.assert_called_once_with(
            project_id=10,
            user_id=100,
        )

    def test_get_by_project_id_returns_empty_list(
        self,
        idea_service,
    ):
        idea_service.idea_repository.get_by_project_id.return_value = []

        result = idea_service.get_by_project_id(
            project_id=10,
            user_id=100,
        )

        assert result == []

    def test_get_by_project_id_rejects_closed_service(
        self,
        idea_service,
    ):
        idea_service._closed = True

        with pytest.raises(RuntimeError):
            idea_service.get_by_project_id(
                project_id=10,
                user_id=100,
            )

        idea_service.idea_repository.get_by_project_id.assert_not_called()

    # ---------------------------------------------------------
    # UPDATE
    # ---------------------------------------------------------

    def test_update_success(
        self,
        idea_service,
        idea,
    ):
        idea_service.idea_repository.get_by_id.return_value = idea
        idea_service.idea_repository.update.return_value = idea

        data = IdeaUpdate(title="Updated title")

        result = idea_service.update(
            idea_id=1,
            data=data,
            user_id=100,
        )

        assert result is idea

        idea_service.idea_repository.update.assert_called_once_with(
            idea,
            title="Updated title",
        )

        idea_service.db.commit.assert_called_once()
        idea_service.db.refresh.assert_called_once_with(idea)

    def test_update_converts_enum_values(
        self,
        idea_service,
        idea,
    ):
        idea_service.idea_repository.get_by_id.return_value = idea
        idea_service.idea_repository.update.return_value = idea

        data = IdeaUpdate(
            duration_minutes=IdeaDurationMinutes.THIRTY,
            status=IdeaStatus.SAVED,
        )

        idea_service.update(
            idea_id=1,
            data=data,
            user_id=100,
        )

        idea_service.idea_repository.update.assert_called_once_with(
            idea,
            duration_minutes=30,
            status="saved",
        )

        idea_service.db.commit.assert_called_once()

    def test_update_rejects_missing_idea(
        self,
        idea_service,
    ):
        idea_service.idea_repository.get_by_id.return_value = None

        data = IdeaUpdate(title="Updated title")

        with pytest.raises(IdeaNotFoundError):
            idea_service.update(
                idea_id=999,
                data=data,
                user_id=100,
            )

        idea_service.db.rollback.assert_called_once()
        idea_service.idea_repository.update.assert_not_called()

    def test_update_rolls_back_when_persistence_fails(
        self,
        idea_service,
        idea,
    ):
        idea_service.idea_repository.get_by_id.return_value = idea
        idea_service.idea_repository.update.side_effect = RuntimeError(
            "Database error"
        )

        data = IdeaUpdate(title="Updated title")

        with pytest.raises(RuntimeError, match="Database error"):
            idea_service.update(
                idea_id=1,
                data=data,
                user_id=100,
            )

        idea_service.db.rollback.assert_called_once()
        idea_service.db.commit.assert_not_called()

    def test_update_rolls_back_when_commit_fails(
        self,
        idea_service,
        idea,
    ):
        idea_service.idea_repository.get_by_id.return_value = idea
        idea_service.idea_repository.update.return_value = idea
        idea_service.db.commit.side_effect = RuntimeError("Commit failed")

        data = IdeaUpdate(title="Updated title")

        with pytest.raises(RuntimeError, match="Commit failed"):
            idea_service.update(
                idea_id=1,
                data=data,
                user_id=100,
            )

        idea_service.db.rollback.assert_called_once()

    def test_update_rejects_closed_service(
        self,
        idea_service,
    ):
        idea_service._closed = True

        data = IdeaUpdate(title="Updated title")

        with pytest.raises(RuntimeError):
            idea_service.update(
                idea_id=1,
                data=data,
                user_id=100,
            )

        idea_service.idea_repository.get_by_id.assert_not_called()

    # ---------------------------------------------------------
    # DELETE
    # ---------------------------------------------------------

    def test_delete_success(
        self,
        idea_service,
        idea,
    ):
        idea_service.idea_repository.get_by_id.return_value = idea

        result = idea_service.delete(
            idea_id=1,
            user_id=100,
        )

        assert result is None

        idea_service.idea_repository.delete.assert_called_once_with(idea)
        idea_service.db.commit.assert_called_once()

    def test_delete_rejects_missing_idea(
        self,
        idea_service,
    ):
        idea_service.idea_repository.get_by_id.return_value = None

        with pytest.raises(IdeaNotFoundError):
            idea_service.delete(
                idea_id=999,
                user_id=100,
            )

        idea_service.db.rollback.assert_called_once()
        idea_service.idea_repository.delete.assert_not_called()

    def test_delete_rolls_back_when_persistence_fails(
        self,
        idea_service,
        idea,
    ):
        idea_service.idea_repository.get_by_id.return_value = idea
        idea_service.idea_repository.delete.side_effect = RuntimeError(
            "Database error"
        )

        with pytest.raises(RuntimeError, match="Database error"):
            idea_service.delete(
                idea_id=1,
                user_id=100,
            )

        idea_service.db.rollback.assert_called_once()
        idea_service.db.commit.assert_not_called()

    def test_delete_rolls_back_when_commit_fails(
        self,
        idea_service,
        idea,
    ):
        idea_service.idea_repository.get_by_id.return_value = idea
        idea_service.db.commit.side_effect = RuntimeError("Commit failed")

        with pytest.raises(RuntimeError, match="Commit failed"):
            idea_service.delete(
                idea_id=1,
                user_id=100,
            )

        idea_service.db.rollback.assert_called_once()

    def test_delete_rejects_closed_service(
        self,
        idea_service,
    ):
        idea_service._closed = True

        with pytest.raises(RuntimeError):
            idea_service.delete(
                idea_id=1,
                user_id=100,
            )

        idea_service.idea_repository.get_by_id.assert_not_called()
