
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.domains.ideas.schemas import (
    IdeaDurationMinutes,
    IdeaGenerate,
    IdeaGenerationSource,
    IdeaSection,
)
from app.domains.ideas.service import (
    IdeaService,
    ProjectNotFoundError,
    ResearchNotCompletedError,
    ResearchNotFoundError,
)
from app.orchestrate.context.context_builder import ContextBuilder
from app.orchestrate.editorial.idea_generator import IdeaGenerator
from app.orchestrate.retrieval.knowledge_retriever import KnowledgeRetriever


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def project():
    return SimpleNamespace(
        id=1,
        name="Warcraft Lore",
        user_id=10,
    )


@pytest.fixture
def research():
    return SimpleNamespace(
        id=20,
        project_id=1,
        query="What led to Arthas becoming the Lich King?",
        result="Research findings about Arthas.",
        status="completed",
    )


@pytest.fixture
def generated_sections():
    return [
        IdeaSection(
            title="Introduction",
            summary="Introduces Arthas and his role in Lordaeron.",
        ),
        IdeaSection(
            title="The Fall of Arthas",
            summary="Explains the events that led to his corruption.",
        ),
        IdeaSection(
            title="Conclusion",
            summary="Summarizes the consequences of Arthas's transformation.",
        ),
    ]


@pytest.fixture
def generated_content(generated_sections):
    return SimpleNamespace(
        title="The Fall of Arthas",
        description="An explanatory video about Arthas's fall.",
        duration_minutes=IdeaDurationMinutes.THIRTY,
        editorial_rationale="A major narrative development in Warcraft.",
        sections=generated_sections,
    )


@pytest.fixture
def persisted_idea():
    return SimpleNamespace(
        id=100,
        project_id=1,
        research_id=None,
        title="The Fall of Arthas",
        description="An explanatory video about Arthas's fall.",
        duration_minutes=30,
        editorial_rationale="A major narrative development in Warcraft.",
        generation_source="project_based",
        status="generated",
    )


@pytest.fixture
def retrieved_chunks():
    return [
        SimpleNamespace(
            content="Warcraft lore context.",
        )
    ]


@pytest.fixture
def mock_knowledge_retriever():
    retriever = MagicMock(spec=KnowledgeRetriever)
    retriever.retrieve_many = AsyncMock(return_value=[])
    retriever.close = AsyncMock()
    return retriever


@pytest.fixture
def mock_context_builder():
    builder = MagicMock(spec=ContextBuilder)
    builder.build.return_value = "Formatted Warcraft context."
    return builder


@pytest.fixture
def mock_idea_generator(generated_content):
    generator = MagicMock(spec=IdeaGenerator)
    generator.generate = AsyncMock(return_value=generated_content)
    return generator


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

    service.project_repository = MagicMock()
    service.research_repository = MagicMock()
    service.idea_repository = MagicMock()

    return service


@pytest.fixture
def generate_data():
    return IdeaGenerate(
        project_id=1,
        generation_prompt="Focus on the narrative consequences.",
    )


@pytest.mark.asyncio
class TestIdeaService:

    async def test_generate_project_based_idea(
        self,
        idea_service,
        project,
        generate_data,
        generated_content,
        persisted_idea,
        mock_knowledge_retriever,
        mock_context_builder,
        mock_idea_generator,
        db,
    ):
        idea_service.project_repository.get_by_id.return_value = project
        idea_service.idea_repository.create.return_value = persisted_idea

        result = await idea_service.generate(
            data=generate_data,
            user_id=10,
        )

        assert result is persisted_idea

        idea_service.project_repository.get_by_id.assert_called_once_with(
            project_id=1,
            user_id=10,
        )

        mock_knowledge_retriever.retrieve_many.assert_awaited_once_with(
            [
                "Warcraft Lore\nFocus on the narrative consequences.",
                (
                    "Warcraft Lore\nFocus on the narrative consequences.\n"
                    "Historical origins and background, initial circumstances, "
                    "founding events and early development."
                ),
                (
                    "Warcraft Lore\nFocus on the narrative consequences.\n"
                    "Chronological history, major events, conflicts, "
                    "turning points, important decisions, causes and consequences."
                ),
                (
                    "Warcraft Lore\nFocus on the narrative consequences.\n"
                    "Important characters, factions, relationships, motivations, "
                    "roles and their influence on the historical events."
                ),
            ],
            top_k=8,
        )

        mock_context_builder.build.assert_called_once_with([])

        mock_idea_generator.generate.assert_awaited_once_with(
            project_name="Warcraft Lore",
            knowledge_context="Formatted Warcraft context.",
            research_query=None,
            research_result=None,
            generation_prompt="Focus on the narrative consequences.",
        )

        idea_service.idea_repository.create.assert_called_once_with(
            project_id=1,
            research_id=None,
            user_id=10,
            title="The Fall of Arthas",
            description="An explanatory video about Arthas's fall.",
            duration_minutes=30,
            editorial_rationale="A major narrative development in Warcraft.",
            generation_source=IdeaGenerationSource.PROJECT_BASED.value,
            sections=[
                section.model_dump()
                for section in generated_content.sections
            ],
        )

        db.commit.assert_called_once()
        db.refresh.assert_called_once_with(persisted_idea)

    def test_build_retrieval_queries_returns_four_complementary_queries(self):
        queries = IdeaService._build_retrieval_queries(
            project_name="Warcraft Lore",
            research_query="What led to Arthas becoming the Lich King?",
            generation_prompt="Focus on the narrative consequences.",
        )

        assert len(queries) == 4
        assert all("Warcraft Lore" in query for query in queries)
        assert all(
            "What led to Arthas becoming the Lich King?" in query
            for query in queries
        )
        assert all(
            "Focus on the narrative consequences." in query
            for query in queries
        )
        assert "Historical origins and background" in queries[1]
        assert "Chronological history" in queries[2]
        assert "causes and consequences" in queries[2]
        assert "Important characters, factions" in queries[3]

    def test_build_retrieval_queries_without_optional_context(self):
        queries = IdeaService._build_retrieval_queries(
            project_name="Warcraft Lore",
            research_query=None,
            generation_prompt=None,
        )

        assert len(queries) == 4
        assert queries[0] == "Warcraft Lore"
        assert all("Warcraft Lore" in query for query in queries)

    async def test_generate_research_based_idea(
        self,
        idea_service,
        project,
        research,
        generated_content,
        persisted_idea,
        mock_idea_generator,
        mock_knowledge_retriever,
    ):
        data = IdeaGenerate(
            project_id=1,
            research_id=20,
        )

        idea_service.project_repository.get_by_id.return_value = project
        idea_service.research_repository.get_by_id.return_value = research
        idea_service.idea_repository.create.return_value = persisted_idea

        await idea_service.generate(data=data, user_id=10)

        mock_knowledge_retriever.retrieve_many.assert_awaited_once_with(
            [
                (
                    "Warcraft Lore\n"
                    "What led to Arthas becoming the Lich King?"
                ),
                (
                    "Warcraft Lore\n"
                    "What led to Arthas becoming the Lich King?\n"
                    "Historical origins and background, initial circumstances, "
                    "founding events and early development."
                ),
                (
                    "Warcraft Lore\n"
                    "What led to Arthas becoming the Lich King?\n"
                    "Chronological history, major events, conflicts, "
                    "turning points, important decisions, causes and consequences."
                ),
                (
                    "Warcraft Lore\n"
                    "What led to Arthas becoming the Lich King?\n"
                    "Important characters, factions, relationships, motivations, "
                    "roles and their influence on the historical events."
                ),
            ],
            top_k=8,
        )

        mock_idea_generator.generate.assert_awaited_once_with(
            project_name="Warcraft Lore",
            knowledge_context="Formatted Warcraft context.",
            research_query=research.query,
            research_result=research.result,
            generation_prompt=None,
        )

        idea_service.idea_repository.create.assert_called_once_with(
            project_id=1,
            research_id=20,
            user_id=10,
            title=generated_content.title,
            description=generated_content.description,
            duration_minutes=30,
            editorial_rationale=generated_content.editorial_rationale,
            generation_source=IdeaGenerationSource.RESEARCH_BASED.value,
            sections=[
                section.model_dump()
                for section in generated_content.sections
            ],
        )

    async def test_generate_rejects_missing_project(
        self,
        idea_service,
        generate_data,
        mock_knowledge_retriever,
        mock_idea_generator,
        db,
    ):
        idea_service.project_repository.get_by_id.return_value = None

        with pytest.raises(
            ProjectNotFoundError,
            match="Project not found.",
        ):
            await idea_service.generate(
                data=generate_data,
                user_id=10,
            )

        mock_knowledge_retriever.retrieve_many.assert_not_awaited()
        mock_idea_generator.generate.assert_not_awaited()
        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    async def test_generate_rejects_missing_research(
        self,
        idea_service,
        project,
        mock_knowledge_retriever,
        mock_idea_generator,
        db,
    ):
        data = IdeaGenerate(
            project_id=1,
            research_id=20,
        )

        idea_service.project_repository.get_by_id.return_value = project
        idea_service.research_repository.get_by_id.return_value = None

        with pytest.raises(
            ResearchNotFoundError,
            match="Research not found.",
        ):
            await idea_service.generate(data=data, user_id=10)

        mock_knowledge_retriever.retrieve_many.assert_not_awaited()
        mock_idea_generator.generate.assert_not_awaited()
        db.rollback.assert_called_once()

    async def test_generate_rejects_research_from_another_project(
        self,
        idea_service,
        project,
        research,
        mock_knowledge_retriever,
        mock_idea_generator,
        db,
    ):
        research.project_id = 2

        data = IdeaGenerate(
            project_id=1,
            research_id=20,
        )

        idea_service.project_repository.get_by_id.return_value = project
        idea_service.research_repository.get_by_id.return_value = research

        with pytest.raises(
            ResearchNotFoundError,
            match="Research not found.",
        ):
            await idea_service.generate(data=data, user_id=10)

        mock_knowledge_retriever.retrieve_many.assert_not_awaited()
        mock_idea_generator.generate.assert_not_awaited()
        db.rollback.assert_called_once()

    @pytest.mark.parametrize(
        "status",
        ["pending", "processing", "failed"],
    )
    async def test_generate_rejects_incomplete_research_status(
        self,
        idea_service,
        project,
        research,
        status,
        mock_knowledge_retriever,
        mock_idea_generator,
        db,
    ):
        research.status = status

        data = IdeaGenerate(
            project_id=1,
            research_id=20,
        )

        idea_service.project_repository.get_by_id.return_value = project
        idea_service.research_repository.get_by_id.return_value = research

        with pytest.raises(
            ResearchNotCompletedError,
            match="Research must be completed and have a result.",
        ):
            await idea_service.generate(data=data, user_id=10)

        mock_knowledge_retriever.retrieve_many.assert_not_awaited()
        mock_idea_generator.generate.assert_not_awaited()
        db.rollback.assert_called_once()

    @pytest.mark.parametrize(
        "result",
        [None, "", "   "],
    )
    async def test_generate_rejects_research_without_result(
        self,
        idea_service,
        project,
        research,
        result,
        mock_knowledge_retriever,
        mock_idea_generator,
        db,
    ):
        research.result = result

        data = IdeaGenerate(
            project_id=1,
            research_id=20,
        )

        idea_service.project_repository.get_by_id.return_value = project
        idea_service.research_repository.get_by_id.return_value = research

        with pytest.raises(
            ResearchNotCompletedError,
            match="Research must be completed and have a result.",
        ):
            await idea_service.generate(data=data, user_id=10)

        mock_knowledge_retriever.retrieve_many.assert_not_awaited()
        mock_idea_generator.generate.assert_not_awaited()
        db.rollback.assert_called_once()

    async def test_generate_uses_retrieved_context(
        self,
        idea_service,
        project,
        generate_data,
        retrieved_chunks,
        mock_knowledge_retriever,
        mock_context_builder,
        mock_idea_generator,
        persisted_idea,
    ):
        idea_service.project_repository.get_by_id.return_value = project
        idea_service.idea_repository.create.return_value = persisted_idea

        mock_knowledge_retriever.retrieve_many.return_value = retrieved_chunks

        await idea_service.generate(
            data=generate_data,
            user_id=10,
        )

        mock_context_builder.build.assert_called_once_with(
            retrieved_chunks
        )

        mock_idea_generator.generate.assert_awaited_once_with(
            project_name="Warcraft Lore",
            knowledge_context="Formatted Warcraft context.",
            research_query=None,
            research_result=None,
            generation_prompt="Focus on the narrative consequences.",
        )

    async def test_generate_rolls_back_when_retrieval_fails(
        self,
        idea_service,
        project,
        generate_data,
        mock_knowledge_retriever,
        mock_idea_generator,
        db,
    ):
        idea_service.project_repository.get_by_id.return_value = project

        mock_knowledge_retriever.retrieve_many.side_effect = RuntimeError(
            "Retrieval failed."
        )

        with pytest.raises(
            RuntimeError,
            match="Retrieval failed.",
        ):
            await idea_service.generate(
                data=generate_data,
                user_id=10,
            )

        mock_idea_generator.generate.assert_not_awaited()
        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    async def test_generate_rolls_back_when_generation_fails(
        self,
        idea_service,
        project,
        generate_data,
        mock_idea_generator,
        db,
    ):
        idea_service.project_repository.get_by_id.return_value = project

        mock_idea_generator.generate.side_effect = RuntimeError(
            "Generation failed."
        )

        with pytest.raises(
            RuntimeError,
            match="Generation failed.",
        ):
            await idea_service.generate(
                data=generate_data,
                user_id=10,
            )

        idea_service.idea_repository.create.assert_not_called()
        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    async def test_generate_rolls_back_when_persistence_fails(
        self,
        idea_service,
        project,
        generate_data,
        db,
    ):
        idea_service.project_repository.get_by_id.return_value = project

        idea_service.idea_repository.create.side_effect = RuntimeError(
            "Persistence failed."
        )

        with pytest.raises(
            RuntimeError,
            match="Persistence failed.",
        ):
            await idea_service.generate(
                data=generate_data,
                user_id=10,
            )

        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    async def test_generate_rolls_back_when_repository_returns_none(
        self,
        idea_service,
        project,
        generate_data,
        db,
    ):
        idea_service.project_repository.get_by_id.return_value = project
        idea_service.idea_repository.create.return_value = None

        with pytest.raises(
            RuntimeError,
            match="Unable to persist the generated idea.",
        ):
            await idea_service.generate(
                data=generate_data,
                user_id=10,
            )

        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    async def test_generate_rolls_back_when_commit_fails(
        self,
        idea_service,
        project,
        generate_data,
        persisted_idea,
        db,
    ):
        idea_service.project_repository.get_by_id.return_value = project
        idea_service.idea_repository.create.return_value = persisted_idea

        db.commit.side_effect = RuntimeError("Commit failed.")

        with pytest.raises(
            RuntimeError,
            match="Commit failed.",
        ):
            await idea_service.generate(
                data=generate_data,
                user_id=10,
            )

        db.rollback.assert_called_once()

    async def test_generate_rejects_closed_service(
        self,
        idea_service,
        generate_data,
        mock_knowledge_retriever,
        db,
    ):
        await idea_service.close()

        with pytest.raises(
            RuntimeError,
            match="IdeaService is already closed.",
        ):
            await idea_service.generate(
                data=generate_data,
                user_id=10,
            )

        mock_knowledge_retriever.retrieve_many.assert_not_awaited()
        db.commit.assert_not_called()

    async def test_close_is_idempotent_for_injected_dependencies(
        self,
        idea_service,
        mock_knowledge_retriever,
        mock_idea_generator,
    ):
        await idea_service.close()
        await idea_service.close()

        mock_knowledge_retriever.close.assert_not_awaited()
        mock_idea_generator.generate.assert_not_awaited()
