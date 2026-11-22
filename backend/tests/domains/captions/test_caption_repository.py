import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.domains.projects.project import Project
from app.domains.screenplays.screenplay import Screenplay
from app.domains.ideas.idea import Idea
from app.domains.voice.voice import VoiceGeneration
from app.domains.caption.caption import CaptionGeneration
from app.domains.caption.repository import CaptionRepository
from app.users.user import User


# ---------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------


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
    return CaptionRepository(db_session)


def make_project(db_session, user_id, name="Test Project"):
    project = Project(name=name, user_id=user_id)
    db_session.add(project)
    db_session.flush()
    return project


def make_idea(db_session, project_id):
    idea = Idea(
        project_id=project_id,
        research_id=None,
        title="Test Idea",
        description="An explanatory video about Warcraft lore.",
        duration_minutes=10,
        editorial_rationale="A relevant historical topic.",
        generation_source="project_based",
        status="generated",
        sections=[
            {
                "title": "Historical context",
                "summary": "Explain the historical context.",
            }
        ],
    )
    db_session.add(idea)
    db_session.flush()
    return idea


def make_screenplay(db_session, project_id, idea_id, title="Test Screenplay"):
    screenplay = Screenplay(
        project_id=project_id,
        idea_id=idea_id,
        section_index=0,
        section_title="Historical context",
        title=title,
        content={
            "blocks": [
                {
                    "index": 0,
                    "title": "Introduction",
                    "narration": "A test narration.",
                    "visual_direction": "Show the map.",
                }
            ]
        },
        status="saved",
    )
    db_session.add(screenplay)
    db_session.flush()
    return screenplay


def make_voice_generation(
    db_session,
    screenplay_id,
    status="completed",
):
    generation = VoiceGeneration(
        screenplay_id=screenplay_id,
        block_index=0,
        provider="qwen",
        model="Qwen3-TTS-12Hz-0.6B-CustomVoice",
        voice_id="Ryan",
        language="Portuguese",
        source_text="A test narration.",
        status=status,
        attempts=1,
        audio_path="media/voice/test.wav" if status == "completed" else None,
    )
    db_session.add(generation)
    db_session.flush()
    return generation


def make_caption_generation(
    db_session,
    voice_generation_id,
    status="queued",
    segments=None,
    attempts=0,
    started_at=None,
    created_at=None,
):
    generation = CaptionGeneration(
        voice_generation_id=voice_generation_id,
        segments=segments if segments is not None else [],
        status=status,
        attempts=attempts,
        started_at=started_at,
    )

    if created_at is not None:
        generation.created_at = created_at

    db_session.add(generation)
    db_session.flush()
    return generation


def make_owned_voice_generation(db_session, user_id, status="completed"):
    project = make_project(db_session, user_id)
    idea = make_idea(db_session, project.id)
    screenplay = make_screenplay(db_session, project.id, idea.id)
    voice_generation = make_voice_generation(
        db_session,
        screenplay.id,
        status=status,
    )
    return voice_generation


# ---------------------------------------------------------------------
# Creation
# ---------------------------------------------------------------------


class TestCaptionRepositoryCreation:
    def test_create_caption_generation(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session,
            project_owner.id,
            status="completed",
        )

        generation = repository.create(
            voice_generation_id=voice_generation.id,
            user_id=project_owner.id,
        )

        assert generation is not None
        assert generation.id is not None
        assert generation.voice_generation_id == voice_generation.id
        assert generation.segments == []
        assert generation.status == "queued"
        assert generation.attempts == 0

    def test_create_with_voice_generation_owned_by_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
    ):
        voice_generation = make_owned_voice_generation(
            db_session,
            project_owner.id,
            status="completed",
        )

        generation = repository.create(
            voice_generation_id=voice_generation.id,
            user_id=another_user.id,
        )

        assert generation is None

    def test_create_with_nonexistent_voice_generation(
        self,
        repository,
        project_owner,
    ):
        generation = repository.create(
            voice_generation_id=999999,
            user_id=project_owner.id,
        )

        assert generation is None

    @pytest.mark.parametrize("status", ["queued", "processing", "failed"])
    def test_create_with_voice_generation_not_completed(
        self,
        db_session,
        repository,
        project_owner,
        status,
    ):
        voice_generation = make_owned_voice_generation(
            db_session,
            project_owner.id,
            status=status,
        )

        generation = repository.create(
            voice_generation_id=voice_generation.id,
            user_id=project_owner.id,
        )

        assert generation is None


# ---------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------


class TestCaptionRepositoryRetrieval:
    def test_get_by_id(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        created = make_caption_generation(db_session, voice_generation.id)

        generation = repository.get_by_id(
            generation_id=created.id,
            user_id=project_owner.id,
        )

        assert generation is not None
        assert generation.id == created.id
        assert generation.voice_generation_id == voice_generation.id

    def test_get_by_id_with_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        created = make_caption_generation(db_session, voice_generation.id)

        generation = repository.get_by_id(
            generation_id=created.id,
            user_id=another_user.id,
        )

        assert generation is None

    def test_get_by_id_with_nonexistent_id(self, repository, project_owner):
        generation = repository.get_by_id(
            generation_id=999999,
            user_id=project_owner.id,
        )

        assert generation is None

    def test_get_by_voice_generation_id(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        first = make_caption_generation(db_session, voice_generation.id)
        second = make_caption_generation(db_session, voice_generation.id)

        generations = repository.get_by_voice_generation_id(
            voice_generation_id=voice_generation.id,
            user_id=project_owner.id,
        )

        assert len(generations) == 2
        assert {item.id for item in generations} == {first.id, second.id}

    def test_get_by_voice_generation_id_with_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        make_caption_generation(db_session, voice_generation.id)

        generations = repository.get_by_voice_generation_id(
            voice_generation_id=voice_generation.id,
            user_id=another_user.id,
        )

        assert generations == []

    def test_get_by_voice_generation_id_without_generations(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )

        generations = repository.get_by_voice_generation_id(
            voice_generation_id=voice_generation.id,
            user_id=project_owner.id,
        )

        assert generations == []

    def test_get_by_voice_generation_id_orders_newest_first(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        older = make_caption_generation(db_session, voice_generation.id)
        newer = make_caption_generation(db_session, voice_generation.id)

        generations = repository.get_by_voice_generation_id(
            voice_generation_id=voice_generation.id,
            user_id=project_owner.id,
        )

        assert [item.id for item in generations] == [newer.id, older.id]


# ---------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------


class TestCaptionRepositoryUpdate:
    def test_update_caption_generation(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        generation = make_caption_generation(db_session, voice_generation.id)
        completed_at = datetime.now(timezone.utc)
        segments = [
            {
                "index": 0,
                "text": "Theramore was established.",
                "start": 0.0,
                "end": 2.5,
            },
            {
                "index": 1,
                "text": "It became a strategic settlement.",
                "start": 2.5,
                "end": 5.0,
            },
        ]

        updated = repository.update(
            generation,
            segments=segments,
            status="completed",
            completed_at=completed_at,
        )

        assert updated.segments == segments
        assert updated.status == "completed"
        assert updated.completed_at == completed_at

    def test_update_caption_generation_error(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        generation = make_caption_generation(db_session, voice_generation.id)

        updated = repository.update(
            generation,
            status="failed",
            error_message="Caption provider failed.",
        )

        assert updated.status == "failed"
        assert updated.error_message == "Caption provider failed."
        assert updated.segments == []

    def test_update_without_changing_existing_segments(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        existing_segments = [
            {
                "index": 0,
                "text": "Existing caption.",
                "start": 0.0,
                "end": 2.0,
            }
        ]
        generation = make_caption_generation(
            db_session,
            voice_generation.id,
            segments=existing_segments,
        )

        updated = repository.update(generation, status="completed")

        assert updated.status == "completed"
        assert updated.segments == existing_segments


# ---------------------------------------------------------------------
# Deletion
# ---------------------------------------------------------------------


class TestCaptionRepositoryDeletion:
    def test_delete_caption_generation(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        generation = make_caption_generation(db_session, voice_generation.id)
        generation_id = generation.id

        repository.delete(generation)

        assert db_session.get(CaptionGeneration, generation_id) is None


# ---------------------------------------------------------------------
# Session behavior
# ---------------------------------------------------------------------


class TestCaptionRepositorySessionBehavior:
    def test_repository_does_not_commit(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )

        repository.create(
            voice_generation_id=voice_generation.id,
            user_id=project_owner.id,
        )

        assert db_session.in_transaction()


# ---------------------------------------------------------------------
# Queue claiming
# ---------------------------------------------------------------------


class TestCaptionRepositoryClaiming:
    def test_claim_next_queued_generation(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        generation = make_caption_generation(
            db_session,
            voice_generation.id,
            status="queued",
            attempts=0,
        )

        claimed = repository.claim_next_queued()

        assert claimed is not None
        assert claimed.id == generation.id
        assert claimed.status == "processing"
        assert claimed.started_at is not None
        assert claimed.attempts == 1
        assert claimed.error_message is None

    def test_claim_returns_none_when_queue_is_empty(
        self,
        repository,
    ):
        claimed = repository.claim_next_queued()

        assert claimed is None

    def test_claim_ignores_non_queued_generations(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        make_caption_generation(
            db_session,
            voice_generation.id,
            status="processing",
        )

        claimed = repository.claim_next_queued()

        assert claimed is None

    def test_claims_oldest_queued_generation_first(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        older = make_caption_generation(db_session, voice_generation.id)
        newer = make_caption_generation(db_session, voice_generation.id)

        claimed = repository.claim_next_queued()

        assert claimed is not None
        assert claimed.id == older.id
        assert newer.status == "queued"


# ---------------------------------------------------------------------
# Recovery
# ---------------------------------------------------------------------


class TestCaptionRepositoryRecovery:
    def test_recover_stale_generation_to_queued(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        old_started_at = datetime.now(timezone.utc) - timedelta(hours=2)
        generation = make_caption_generation(
            db_session,
            voice_generation.id,
            status="processing",
            attempts=1,
            started_at=old_started_at,
        )

        recovered = repository.recover_stale_generations(
            timeout_seconds=3600,
            max_attempts=3,
        )

        assert recovered == 1
        assert generation.status == "queued"
        assert generation.started_at is None
        assert generation.attempts == 1
        assert generation.error_message is None

    def test_mark_stale_generation_as_failed_after_max_attempts(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        old_started_at = datetime.now(timezone.utc) - timedelta(hours=2)
        generation = make_caption_generation(
            db_session,
            voice_generation.id,
            status="processing",
            attempts=3,
            started_at=old_started_at,
        )

        recovered = repository.recover_stale_generations(
            timeout_seconds=3600,
            max_attempts=3,
        )

        assert recovered == 1
        assert generation.status == "failed"
        assert generation.started_at == old_started_at
        assert generation.attempts == 3
        assert (
            generation.error_message
            == "Maximum generation attempts exceeded."
        )

    def test_ignore_generation_within_timeout(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        recent_started_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        generation = make_caption_generation(
            db_session,
            voice_generation.id,
            status="processing",
            attempts=1,
            started_at=recent_started_at,
        )

        recovered = repository.recover_stale_generations(
            timeout_seconds=3600,
            max_attempts=3,
        )

        assert recovered == 0
        assert generation.status == "processing"
        assert generation.started_at == recent_started_at

    def test_recover_generation_without_started_at(
        self,
        db_session,
        repository,
        project_owner,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        old_created_at = datetime.now(timezone.utc) - timedelta(hours=2)
        generation = make_caption_generation(
            db_session,
            voice_generation.id,
            status="processing",
            attempts=1,
            started_at=None,
            created_at=old_created_at,
        )

        recovered = repository.recover_stale_generations(
            timeout_seconds=3600,
            max_attempts=3,
        )

        assert recovered == 1
        assert generation.status == "queued"
        assert generation.started_at is None

    @pytest.mark.parametrize(
        ("timeout_seconds", "max_attempts"),
        [
            (0, 3),
            (-1, 3),
            (3600, 0),
            (3600, -1),
        ],
    )
    def test_recovery_rejects_invalid_parameters(
        self,
        repository,
        timeout_seconds,
        max_attempts,
    ):
        with pytest.raises(ValueError):
            repository.recover_stale_generations(
                timeout_seconds=timeout_seconds,
                max_attempts=max_attempts,
            )

    def test_recovery_does_not_commit(
        self,
        db_session,
        repository,
        project_owner,
        monkeypatch,
    ):
        voice_generation = make_owned_voice_generation(
            db_session, project_owner.id
        )
        old_started_at = datetime.now(timezone.utc) - timedelta(hours=2)
        make_caption_generation(
            db_session,
            voice_generation.id,
            status="processing",
            attempts=1,
            started_at=old_started_at,
        )

        def fail_if_committed():
            raise AssertionError("Repository must not commit the transaction.")

        monkeypatch.setattr(db_session, "commit", fail_if_committed)

        recovered = repository.recover_stale_generations(
            timeout_seconds=3600,
            max_attempts=3,
        )

        assert recovered == 1
        assert db_session.in_transaction()
