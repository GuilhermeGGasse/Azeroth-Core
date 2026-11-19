
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.domains.projects.project import Project
from app.domains.screenplays.screenplay import Screenplay
from app.domains.ideas.idea import Idea
from app.domains.voice.repository import VoiceRepository
from app.domains.voice.voice import VoiceGeneration
from app.users.user import User


# ---------------------------------------------------------------------
# Fixtures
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
    return VoiceRepository(db_session)


def make_project(db_session, user_id, name="Test Project"):
    project = Project(
        name=name,
        user_id=user_id,
    )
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


def make_screenplay(
    db_session,
    project_id,
    idea_id,
    title="Test Screenplay",
):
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
    block_index=0,
    status="queued",
    attempts=0,
    started_at=None,
    created_at=None,
):
    generation = VoiceGeneration(
        screenplay_id=screenplay_id,
        block_index=block_index,
        provider="qwen",
        model="Qwen3-TTS-12Hz-0.6B-CustomVoice",
        voice_id="Ryan",
        language="Portuguese",
        source_text="A test narration.",
        status=status,
        attempts=attempts,
        started_at=started_at,
    )

    if created_at is not None:
        generation.created_at = created_at

    db_session.add(generation)
    db_session.flush()

    return generation



# ---------------------------------------------------------------------
# Creation
# ---------------------------------------------------------------------


class TestVoiceRepositoryCreation:

    def test_create_voice_generation(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        generation = repository.create(
            screenplay_id=screenplay.id,
            user_id=project_owner.id,
            block_index=0,
            provider="qwen",
            model="Qwen3-TTS-12Hz-0.6B-CustomVoice",
            voice_id="Ryan",
            language="Portuguese",
            source_text="Theramore was established in Kalimdor.",
        )

        assert generation is not None
        assert generation.id is not None
        assert generation.screenplay_id == screenplay.id
        assert generation.block_index == 0
        assert generation.provider == "qwen"
        assert generation.model == "Qwen3-TTS-12Hz-0.6B-CustomVoice"
        assert generation.voice_id == "Ryan"
        assert generation.language == "Portuguese"
        assert generation.source_text == "Theramore was established in Kalimdor."
        assert generation.status == "queued"

    def test_create_with_screenplay_owned_by_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        generation = repository.create(
            screenplay_id=screenplay.id,
            user_id=another_user.id,
            block_index=0,
            provider="qwen",
            model="Qwen3-TTS-12Hz-0.6B-CustomVoice",
            voice_id="Ryan",
            language="Portuguese",
            source_text="Unauthorized narration.",
        )

        assert generation is None

    def test_create_with_nonexistent_screenplay(
        self,
        repository,
        project_owner,
    ):
        generation = repository.create(
            screenplay_id=999999,
            user_id=project_owner.id,
            block_index=0,
            provider="qwen",
            model="Qwen3-TTS-12Hz-0.6B-CustomVoice",
            voice_id="Ryan",
            language="Portuguese",
            source_text="Narration without screenplay.",
        )

        assert generation is None


# ---------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------


class TestVoiceRepositoryRetrieval:

    def test_get_by_id(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )
        created = make_voice_generation(
            db_session,
            screenplay.id,
        )

        generation = repository.get_by_id(
            generation_id=created.id,
            user_id=project_owner.id,
        )

        assert generation is not None
        assert generation.id == created.id
        assert generation.screenplay_id == screenplay.id

    def test_get_by_id_with_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )
        created = make_voice_generation(
            db_session,
            screenplay.id,
        )

        generation = repository.get_by_id(
            generation_id=created.id,
            user_id=another_user.id,
        )

        assert generation is None

    def test_get_by_id_with_nonexistent_id(
        self,
        repository,
        project_owner,
    ):
        generation = repository.get_by_id(
            generation_id=999999,
            user_id=project_owner.id,
        )

        assert generation is None

    def test_get_by_screenplay_id(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        first = make_voice_generation(
            db_session,
            screenplay.id,
            block_index=0,
        )
        second = make_voice_generation(
            db_session,
            screenplay.id,
            block_index=1,
        )

        generations = repository.get_by_screenplay_id(
            screenplay_id=screenplay.id,
            user_id=project_owner.id,
        )

        assert len(generations) == 2
        assert {item.id for item in generations} == {
            first.id,
            second.id,
        }
        assert [item.block_index for item in generations] == [0, 1]

    def test_get_by_screenplay_id_with_another_user(
        self,
        db_session,
        repository,
        project_owner,
        another_user,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )
        make_voice_generation(db_session, screenplay.id)

        generations = repository.get_by_screenplay_id(
            screenplay_id=screenplay.id,
            user_id=another_user.id,
        )

        assert generations == []

    def test_get_by_screenplay_id_without_generations(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        generations = repository.get_by_screenplay_id(
            screenplay_id=screenplay.id,
            user_id=project_owner.id,
        )

        assert generations == []


# ---------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------


class TestVoiceRepositoryUpdate:

    def test_update_voice_generation(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )
        generation = make_voice_generation(
            db_session,
            screenplay.id,
        )

        completed_at = datetime.now(timezone.utc)

        updated = repository.update(
            generation,
            status="completed",
            audio_path="media/voice/200.wav",
            audio_format="wav",
            sample_rate=24000,
            duration=12.5,
            completed_at=completed_at,
        )

        assert updated.status == "completed"
        assert updated.audio_path == "media/voice/200.wav"
        assert updated.audio_format == "wav"
        assert updated.sample_rate == 24000
        assert updated.duration == 12.5
        assert updated.completed_at == completed_at

    def test_update_voice_generation_error(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )
        generation = make_voice_generation(
            db_session,
            screenplay.id,
        )

        updated = repository.update(
            generation,
            status="failed",
            error_message="TTS provider failed.",
        )

        assert updated.status == "failed"
        assert updated.error_message == "TTS provider failed."
        assert updated.audio_path is None

    def test_update_without_changing_existing_audio_metadata(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )
        generation = make_voice_generation(
            db_session,
            screenplay.id,
        )

        generation.audio_path = "media/voice/existing.wav"
        generation.sample_rate = 24000
        generation.duration = 10.0
        db_session.flush()

        updated = repository.update(
            generation,
            status="completed",
        )

        assert updated.status == "completed"
        assert updated.audio_path == "media/voice/existing.wav"
        assert updated.sample_rate == 24000
        assert updated.duration == 10.0


# ---------------------------------------------------------------------
# Deletion
# ---------------------------------------------------------------------


class TestVoiceRepositoryDeletion:

    def test_delete_voice_generation(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )
        generation = make_voice_generation(
            db_session,
            screenplay.id,
        )
        generation_id = generation.id

        repository.delete(generation)

        assert db_session.get(VoiceGeneration, generation_id) is None


# ---------------------------------------------------------------------
# Session behavior
# ---------------------------------------------------------------------


class TestVoiceRepositorySessionBehavior:

    def test_repository_does_not_commit(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        repository.create(
            screenplay_id=screenplay.id,
            user_id=project_owner.id,
            block_index=0,
            provider="qwen",
            model="Qwen3-TTS-12Hz-0.6B-CustomVoice",
            voice_id="Ryan",
            language="Portuguese",
            source_text="Test narration.",
        )

        assert db_session.in_transaction()


# ---------------------------------------------------------------------
# Recovery
# ---------------------------------------------------------------------


class TestVoiceRepositoryRecovery:

    def test_recover_stale_generation_to_queued(
        self,
        db_session,
        repository,
        project_owner,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        old_started_at = datetime.now(timezone.utc) - timedelta(
            hours=2
        )

        generation = make_voice_generation(
            db_session,
            screenplay.id,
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
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        old_started_at = datetime.now(timezone.utc) - timedelta(
            hours=2
        )

        generation = make_voice_generation(
            db_session,
            screenplay.id,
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
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        recent_started_at = datetime.now(timezone.utc) - timedelta(
            minutes=5
        )

        generation = make_voice_generation(
            db_session,
            screenplay.id,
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
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        old_created_at = datetime.now(timezone.utc) - timedelta(
            hours=2
        )

        generation = make_voice_generation(
            db_session,
            screenplay.id,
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

    def test_recovery_does_not_commit(
        self,
        db_session,
        repository,
        project_owner,
        monkeypatch,
    ):
        project = make_project(db_session, project_owner.id)
        idea = make_idea(db_session, project.id)
        screenplay = make_screenplay(
            db_session,
            project.id,
            idea.id,
        )

        old_started_at = datetime.now(timezone.utc) - timedelta(
            hours=2
        )

        make_voice_generation(
            db_session,
            screenplay.id,
            status="processing",
            attempts=1,
            started_at=old_started_at,
        )

        def fail_if_committed():
            raise AssertionError(
                "Repository must not commit the transaction."
            )

        monkeypatch.setattr(db_session, "commit", fail_if_committed)

        recovered = repository.recover_stale_generations(
            timeout_seconds=3600,
            max_attempts=3,
        )

        assert recovered == 1
        assert db_session.in_transaction()

