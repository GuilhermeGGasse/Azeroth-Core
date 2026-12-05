
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.domains.screenplays.schemas import (
    ScreenplayBlock,
    ScreenplayContent,
    ScreenplayCreate,
    ScreenplayGeneratedContent,
    ScreenplayStatus,
    ScreenplayUpdate,
)
from app.domains.screenplays.service import (
    IdeaNotFoundError,
    InvalidIdeaSectionError,
    ProjectNotFoundError,
    ResearchNotCompletedError,
    ScreenplayGenerationError,
    ScreenplayNotFoundError,
    ScreenplayService,
)


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def project():
    return MagicMock(
        id=1,
        name="Warcraft Lore",
    )


@pytest.fixture
def idea():
    return MagicMock(
        id=10,
        project_id=1,
        research_id=None,
        title="The Fall of Theramore",
        description="An educational video about the destruction of Theramore.",
        sections=[
            {
                "title": "Historical context",
                "summary": "Explain the historical context of Theramore.",
            },
            {
                "title": "The destruction",
                "summary": "Explain the events that led to the destruction.",
            },
        ],
    )


@pytest.fixture
def research():
    return MagicMock(
        id=20,
        project_id=1,
        query="What happened to Theramore?",
        result="Research material about the destruction of Theramore.",
        status="completed",
    )


@pytest.fixture
def generated_content():
    return ScreenplayGeneratedContent(
        title="The Fall of Theramore",
        content=ScreenplayContent(
            blocks=[
                ScreenplayBlock(
                    index=0,
                    title="Historical context",
                    narration=(
                        "Theramore was established as a strategic "
                        "settlement in Kalimdor."
                    ),
                    visual_direction=(
                        "Show Theramore's location on the map of Kalimdor."
                    ),
                ),
                ScreenplayBlock(
                    index=1,
                    title="The destruction",
                    narration=(
                        "The city was destroyed during the conflict "
                        "with Garrosh Hellscream."
                    ),
                    visual_direction=(
                        "Present an overview of Theramore before "
                        "and after its destruction."
                    ),
                ),
            ]
        ),
    )


@pytest.fixture
def screenplay():
    return MagicMock(
        id=100,
        project_id=1,
        idea_id=10,
        section_index=0,
        section_title="Historical context",
        title="The Fall of Theramore",
        status="generated",
    )


@pytest.fixture
def knowledge_retriever():
    retriever = MagicMock()
    retriever.retrieve_many = AsyncMock(return_value=["retrieved chunk"])
    retriever.close = AsyncMock()
    return retriever


@pytest.fixture
def context_builder():
    builder = MagicMock()
    builder.build.return_value = "Retrieved Warcraft knowledge context."
    return builder


@pytest.fixture
def screenplay_generator(generated_content):
    generator = MagicMock()
    generator.generate = AsyncMock(return_value=generated_content)
    return generator


@pytest.fixture
def service(
    db,
    knowledge_retriever,
    context_builder,
    screenplay_generator,
):
    service = ScreenplayService(
        db=db,
        knowledge_retriever=knowledge_retriever,
        context_builder=context_builder,
        screenplay_generator=screenplay_generator,
    )

    service.project_repository = MagicMock()
    service.idea_repository = MagicMock()
    service.research_repository = MagicMock()
    service.screenplay_repository = MagicMock()

    return service


# ---------------------------------------------------------------------
# Generate
# ---------------------------------------------------------------------


@pytest.mark.asyncio
async def test_generate_success_without_research(
    service,
    project,
    idea,
    screenplay,
    db,
    knowledge_retriever,
    context_builder,
    screenplay_generator,
):
    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea
    service.screenplay_repository.create.return_value = screenplay

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    result = await service.generate(data=data, user_id=5)

    assert result == screenplay

    service.project_repository.get_by_id.assert_called_once_with(
        project_id=1,
        user_id=5,
    )

    service.idea_repository.get_by_id.assert_called_once_with(
        idea_id=10,
        user_id=5,
    )

    retrieval_queries = service._build_retrieval_queries(
        project_name=project.name,
        idea_title=idea.title,
        idea_description=idea.description,
        section_title="Historical context",
        section_summary="Explain the historical context of Theramore.",
    )

    knowledge_retriever.retrieve_many.assert_awaited_once_with(
        retrieval_queries,
        top_k=8,
    )
    assert len(retrieval_queries) == 4
    context_builder.build.assert_called_once_with(["retrieved chunk"])

    screenplay_generator.generate.assert_awaited_once()

    service.screenplay_repository.create.assert_called_once()

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(screenplay)
    db.rollback.assert_not_called()


@pytest.mark.asyncio
async def test_generate_success_with_research(
    service,
    project,
    idea,
    research,
    screenplay,
    screenplay_generator,
):
    idea.research_id = research.id

    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea
    service.research_repository.get_by_id.return_value = research
    service.screenplay_repository.create.return_value = screenplay

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    result = await service.generate(data=data, user_id=5)

    assert result == screenplay

    service.research_repository.get_by_id.assert_called_once_with(
        research_id=20,
        user_id=5,
    )

    screenplay_generator.generate.assert_awaited_once_with(
        project_name=project.name,
        idea_title=idea.title,
        idea_description=idea.description,
        section_title="Historical context",
        section_summary="Explain the historical context of Theramore.",
        knowledge_context="Retrieved Warcraft knowledge context.",
        previous_content_context="",
        research_query=research.query,
        research_result=research.result,
    )


def test_build_retrieval_queries_covers_complementary_dimensions():
    queries = ScreenplayService._build_retrieval_queries(
        project_name="Warcraft Lore",
        idea_title="The Fall of Theramore",
        idea_description="An educational video about Theramore.",
        section_title="The destruction",
        section_summary="Explain the events that led to the destruction.",
    )

    assert len(queries) == 4

    assert all("The Fall of Theramore" in query for query in queries)
    assert all("The destruction" in query for query in queries)

    assert "historical and contextual information" in queries[0]
    assert "historical events, conflicts" in queries[1]
    assert "chronological information" in queries[2]
    assert "characters, factions, relationships" in queries[3]


@pytest.mark.asyncio
async def test_generate_rejects_missing_project(
    service,
    db,
):
    service.project_repository.get_by_id.return_value = None

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(ProjectNotFoundError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


@pytest.mark.asyncio
async def test_generate_rejects_missing_idea(
    service,
    project,
    db,
):
    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = None

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(IdeaNotFoundError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()


@pytest.mark.asyncio
async def test_generate_rejects_idea_from_another_project(
    service,
    project,
    idea,
    db,
):
    idea.project_id = 999

    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(IdeaNotFoundError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("section_index", [2, 10])
async def test_generate_rejects_invalid_section_index(
    service,
    project,
    idea,
    db,
    section_index,
):
    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=section_index,
    )

    with pytest.raises(InvalidIdeaSectionError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "section",
    [
        {},
        {"title": "", "summary": "Valid summary"},
        {"title": "Valid title", "summary": ""},
        {"title": None, "summary": "Valid summary"},
        {"title": "Valid title", "summary": None},
    ],
)
async def test_generate_rejects_invalid_section_content(
    service,
    project,
    idea,
    db,
    section,
):
    idea.sections = [section]

    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(InvalidIdeaSectionError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()


@pytest.mark.asyncio
async def test_generate_rejects_invalid_sections_structure(
    service,
    project,
    idea,
    db,
):
    idea.sections = {"invalid": "structure"}

    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(InvalidIdeaSectionError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()


@pytest.mark.asyncio
async def test_generate_rejects_missing_research(
    service,
    project,
    idea,
    db,
):
    idea.research_id = 20

    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea
    service.research_repository.get_by_id.return_value = None

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(IdeaNotFoundError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()


@pytest.mark.asyncio
async def test_generate_rejects_research_from_another_project(
    service,
    project,
    idea,
    research,
    db,
):
    idea.research_id = research.id
    research.project_id = 999

    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea
    service.research_repository.get_by_id.return_value = research

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(IdeaNotFoundError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,result",
    [
        ("pending", "Research result"),
        ("processing", "Research result"),
        ("failed", "Research result"),
        ("completed", None),
        ("completed", ""),
    ],
)
async def test_generate_rejects_incomplete_research(
    service,
    project,
    idea,
    research,
    db,
    status,
    result,
):
    idea.research_id = research.id
    research.status = status
    research.result = result

    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea
    service.research_repository.get_by_id.return_value = research

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(ResearchNotCompletedError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()


@pytest.mark.asyncio
async def test_generate_persists_structured_content(
    service,
    project,
    idea,
    generated_content,
    screenplay,
):
    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea
    service.screenplay_repository.create.return_value = screenplay

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=1,
    )

    await service.generate(data=data, user_id=5)

    call_kwargs = service.screenplay_repository.create.call_args.kwargs

    assert call_kwargs["project_id"] == 1
    assert call_kwargs["idea_id"] == 10
    assert call_kwargs["user_id"] == 5
    assert call_kwargs["section_index"] == 1
    assert call_kwargs["section_title"] == "The destruction"
    assert call_kwargs["title"] == generated_content.title
    assert call_kwargs["content"] == generated_content.content.model_dump(
        mode="json"
    )


@pytest.mark.asyncio
async def test_generate_rolls_back_when_persistence_fails(
    service,
    project,
    idea,
    db,
):
    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea
    service.screenplay_repository.create.return_value = None

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(ScreenplayGenerationError):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


@pytest.mark.asyncio
async def test_generate_rolls_back_when_generator_fails(
    service,
    project,
    idea,
    screenplay_generator,
    db,
):
    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea

    screenplay_generator.generate.side_effect = RuntimeError(
        "Generation service unavailable."
    )

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=0,
    )

    with pytest.raises(RuntimeError, match="Generation service unavailable."):
        await service.generate(data=data, user_id=5)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


# ---------------------------------------------------------------------
# Get by ID
# ---------------------------------------------------------------------


def test_get_by_id_success(service, screenplay):
    service.screenplay_repository.get_by_id.return_value = screenplay

    result = service.get_by_id(screenplay_id=100, user_id=5)

    assert result == screenplay

    service.screenplay_repository.get_by_id.assert_called_once_with(
        screenplay_id=100,
        user_id=5,
    )


def test_get_by_id_raises_when_not_found(service):
    service.screenplay_repository.get_by_id.return_value = None

    with pytest.raises(ScreenplayNotFoundError):
        service.get_by_id(screenplay_id=100, user_id=5)


# ---------------------------------------------------------------------
# Get by Project
# ---------------------------------------------------------------------


def test_get_by_project_id_success(
    service,
    project,
    screenplay,
):
    service.project_repository.get_by_id.return_value = project
    service.screenplay_repository.get_by_project_id.return_value = [
        screenplay
    ]

    result = service.get_by_project_id(project_id=1, user_id=5)

    assert result == [screenplay]

    service.screenplay_repository.get_by_project_id.assert_called_once_with(
        project_id=1,
        user_id=5,
    )


def test_get_by_project_id_raises_when_project_not_found(service):
    service.project_repository.get_by_id.return_value = None

    with pytest.raises(ProjectNotFoundError):
        service.get_by_project_id(project_id=1, user_id=5)

    service.screenplay_repository.get_by_project_id.assert_not_called()


# ---------------------------------------------------------------------
# Get by Idea
# ---------------------------------------------------------------------


def test_get_by_idea_id_success(
    service,
    idea,
    screenplay,
):
    service.idea_repository.get_by_id.return_value = idea
    service.screenplay_repository.get_by_idea_id.return_value = [
        screenplay
    ]

    result = service.get_by_idea_id(idea_id=10, user_id=5)

    assert result == [screenplay]

    service.screenplay_repository.get_by_idea_id.assert_called_once_with(
        idea_id=10,
        user_id=5,
    )


def test_get_by_idea_id_raises_when_idea_not_found(service):
    service.idea_repository.get_by_id.return_value = None

    with pytest.raises(IdeaNotFoundError):
        service.get_by_idea_id(idea_id=10, user_id=5)

    service.screenplay_repository.get_by_idea_id.assert_not_called()


# ---------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------


def test_update_success(
    service,
    screenplay,
    db,
):
    service.screenplay_repository.get_by_id.return_value = screenplay

    data = ScreenplayUpdate(
        title="Updated screenplay title",
        status=ScreenplayStatus.SAVED,
    )

    result = service.update(
        screenplay_id=100,
        data=data,
        user_id=5,
    )

    assert result == screenplay

    service.screenplay_repository.update.assert_called_once_with(
        screenplay,
        title="Updated screenplay title",
        content=None,
        status="saved",
    )

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(screenplay)
    db.rollback.assert_not_called()


def test_update_content_success(
    service,
    screenplay,
):
    service.screenplay_repository.get_by_id.return_value = screenplay

    content = ScreenplayContent(
        blocks=[
            ScreenplayBlock(
                index=0,
                title="Updated block",
                narration="Updated narration.",
                visual_direction="Updated visual direction.",
            )
        ]
    )

    data = ScreenplayUpdate(content=content)

    service.update(
        screenplay_id=100,
        data=data,
        user_id=5,
    )

    service.screenplay_repository.update.assert_called_once_with(
        screenplay,
        title=None,
        content=content.model_dump(mode="json"),
        status=None,
    )


def test_update_raises_when_screenplay_not_found(
    service,
    db,
):
    service.screenplay_repository.get_by_id.return_value = None

    data = ScreenplayUpdate(title="Updated title")

    with pytest.raises(ScreenplayNotFoundError):
        service.update(
            screenplay_id=100,
            data=data,
            user_id=5,
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_update_rolls_back_when_repository_fails(
    service,
    screenplay,
    db,
):
    service.screenplay_repository.get_by_id.return_value = screenplay
    service.screenplay_repository.update.side_effect = RuntimeError(
        "Database update failed."
    )

    data = ScreenplayUpdate(title="Updated title")

    with pytest.raises(RuntimeError, match="Database update failed."):
        service.update(
            screenplay_id=100,
            data=data,
            user_id=5,
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


# ---------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------


def test_delete_success(
    service,
    screenplay,
    db,
):
    service.screenplay_repository.get_by_id.return_value = screenplay

    result = service.delete(
        screenplay_id=100,
        user_id=5,
    )

    assert result is None

    service.screenplay_repository.delete.assert_called_once_with(screenplay)

    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_delete_raises_when_screenplay_not_found(
    service,
    db,
):
    service.screenplay_repository.get_by_id.return_value = None

    with pytest.raises(ScreenplayNotFoundError):
        service.delete(
            screenplay_id=100,
            user_id=5,
        )

    service.screenplay_repository.delete.assert_not_called()
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_delete_rolls_back_when_repository_fails(
    service,
    screenplay,
    db,
):
    service.screenplay_repository.get_by_id.return_value = screenplay
    service.screenplay_repository.delete.side_effect = RuntimeError(
        "Database deletion failed."
    )

    with pytest.raises(RuntimeError, match="Database deletion failed."):
        service.delete(
            screenplay_id=100,
            user_id=5,
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


# ---------------------------------------------------------------------
# Close
# ---------------------------------------------------------------------


@pytest.mark.asyncio
async def test_close_closes_owned_knowledge_retriever(
    db,
    screenplay_generator,
):
    knowledge_retriever = MagicMock()
    knowledge_retriever.retrieve_many = AsyncMock()
    knowledge_retriever.close = AsyncMock()

    service = ScreenplayService(
        db=db,
        knowledge_retriever=None,
        screenplay_generator=screenplay_generator,
    )

    service.knowledge_retriever = knowledge_retriever

    await service.close()

    knowledge_retriever.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_close_does_not_close_injected_knowledge_retriever(
    service,
    knowledge_retriever,
):
    await service.close()

    knowledge_retriever.close.assert_not_awaited()


@pytest.mark.asyncio
async def test_close_is_idempotent(
    service,
    knowledge_retriever,
):
    await service.close()
    await service.close()

    knowledge_retriever.close.assert_not_awaited()

@pytest.mark.asyncio
async def test_generate_includes_previous_content_context(
    service,
    project,
    idea,
    screenplay,
    screenplay_generator,
):
    previous_screenplays = [
        MagicMock(
            section_index=0,
            section_title="Historical context",
            title="The Fall of Theramore",
            content={
                "blocks": [
                    {
                        "narration": "Theramore was established in Kalimdor."
                    }
                ]
            },
        )
    ]

    service.project_repository.get_by_id.return_value = project
    service.idea_repository.get_by_id.return_value = idea
    service.screenplay_repository.get_by_id.return_value = None
    service.screenplay_repository.get_by_idea_id.return_value = (
        previous_screenplays
    )
    service.screenplay_repository.create.return_value = screenplay

    service.editorial_context_builder = MagicMock()
    service.editorial_context_builder.build.return_value = (
        "Previously covered: Theramore was established in Kalimdor."
    )

    data = ScreenplayCreate(
        project_id=1,
        idea_id=10,
        section_index=1,
    )

    await service.generate(data=data, user_id=5)

    service.screenplay_repository.get_by_idea_id.assert_called_once_with(
        idea_id=10,
        user_id=5,
    )

    service.editorial_context_builder.build.assert_called_once_with(
        screenplays=previous_screenplays,
        current_section_index=1,
    )

    generator_kwargs = screenplay_generator.generate.call_args.kwargs

    assert generator_kwargs["previous_content_context"] == (
        "Previously covered: Theramore was established in Kalimdor."
    )