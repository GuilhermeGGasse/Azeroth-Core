
from sqlalchemy.orm import Session

from app.domains.ideas.repository import IdeaRepository
from app.domains.projects.repository import ProjectRepository
from app.domains.researches.repository import ResearchRepository
from app.domains.screenplays.repository import ScreenplayRepository
from app.domains.screenplays.screenplay import Screenplay
from app.domains.screenplays.schemas import (
    ScreenplayCreate,
    ScreenplayGeneratedContent,
    ScreenplayStatus,
    ScreenplayUpdate,
)

from app.orchestrate.context.context_builder import ContextBuilder
from app.orchestrate.retrieval.knowledge_retriever import (
    KnowledgeRetriever,
)
from app.orchestrate.editorial.editorial_context_builder import (
    EditorialContextBuilder,
)
from app.orchestrate.editorial.screenplay_generator import ScreenplayGenerator
from app.orchestrate.generation.generator import Generator


class ProjectNotFoundError(Exception):
    """Raised when a project does not exist or is not accessible."""


class IdeaNotFoundError(Exception):
    """Raised when an idea does not exist or is not accessible."""


class ScreenplayNotFoundError(Exception):
    """Raised when a screenplay does not exist or is not accessible."""


class InvalidIdeaSectionError(Exception):
    """Raised when the selected section does not exist in the idea."""


class ScreenplayGenerationError(Exception):
    """Raised when screenplay generation or persistence fails."""


class ResearchNotCompletedError(Exception):
    """Raised when the associated research has no completed result."""


class ScreenplayService:

    def __init__(
        self,
        db: Session,
        knowledge_retriever: KnowledgeRetriever | None = None,
        context_builder: ContextBuilder | None = None,
        screenplay_generator: ScreenplayGenerator | None = None,
        editorial_context_builder: EditorialContextBuilder | None = None,
    ):
        self.db = db

        self.project_repository = ProjectRepository(db)
        self.idea_repository = IdeaRepository(db)
        self.research_repository = ResearchRepository(db)
        self.screenplay_repository = ScreenplayRepository(db)

        self._owns_knowledge_retriever = knowledge_retriever is None

        self.knowledge_retriever = (
            knowledge_retriever
            if knowledge_retriever is not None
            else KnowledgeRetriever(session=db)
        )

        self.context_builder = (
            context_builder
            if context_builder is not None
            else ContextBuilder()
        )

        self.editorial_context_builder = (
            editorial_context_builder
            if editorial_context_builder is not None
            else EditorialContextBuilder()
        )

        self._owns_screenplay_generator = screenplay_generator is None

        self.screenplay_generator = (
            screenplay_generator
            if screenplay_generator is not None
            else ScreenplayGenerator(generator=Generator())
        )

        self._closed = False

    async def generate(
        self,
        data: ScreenplayCreate,
        user_id: int,
    ) -> Screenplay:
        if self.screenplay_generator is None:
            raise RuntimeError(
                "ScreenplayGenerator is not configured."
            )

        try:
            # 1. Validate project ownership.
            project = self.project_repository.get_by_id(
                project_id=data.project_id,
                user_id=user_id,
            )

            if project is None:
                raise ProjectNotFoundError("Project not found.")

            # 2. Retrieve and validate the idea.
            idea = self.idea_repository.get_by_id(
                idea_id=data.idea_id,
                user_id=user_id,
            )

            if idea is None or idea.project_id != project.id:
                raise IdeaNotFoundError("Idea not found.")

            # 3. Validate the selected editorial section.
            sections = idea.sections

            if not isinstance(sections, list):
                raise InvalidIdeaSectionError(
                    "Idea sections have an invalid structure."
                )

            if (
                data.section_index < 0
                or data.section_index >= len(sections)
            ):
                raise InvalidIdeaSectionError(
                    "Selected section does not exist in the idea."
                )

            section = sections[data.section_index]

            section_title = section.get("title")
            section_summary = section.get("summary")

            if (
                not isinstance(section_title, str)
                or not section_title.strip()
                or not isinstance(section_summary, str)
                or not section_summary.strip()
            ):
                raise InvalidIdeaSectionError(
                    "Selected idea section has invalid content."
                )

            # 4. Retrieve optional research information.
            research = None

            if idea.research_id is not None:
                research = self.research_repository.get_by_id(
                    research_id=idea.research_id,
                    user_id=user_id,
                )

                if research is None or research.project_id != project.id:
                    raise IdeaNotFoundError(
                        "The research associated with this idea "
                        "is no longer accessible."
                    )

                if research.status != "completed" or not research.result:
                    raise ResearchNotCompletedError(
                        "The research associated with this idea "
                        "has not been completed."
                    )

            # 5. Retrieve previous screenplays for narrative continuity.
            previous_screenplays = (
                self.screenplay_repository.get_by_idea_id(
                    idea_id=idea.id,
                    user_id=user_id,
                )
            )

            previous_content_context = (
                self.editorial_context_builder.build(
                    screenplays=previous_screenplays,
                    current_section_index=data.section_index,
                )
            )

            # 6. Build complementary retrieval queries.
            retrieval_queries = self._build_retrieval_queries(
                project_name=project.name,
                idea_title=idea.title,
                idea_description=idea.description,
                section_title=section_title,
                section_summary=section_summary,
            )

            # 7. Retrieve complementary Warcraft knowledge.
            retrieved_chunks = await self.knowledge_retriever.retrieve_many(
                retrieval_queries,
                top_k=8,
            )

            # 8. Build the editorial knowledge context.
            knowledge_context = self.context_builder.build(
                retrieved_chunks
            )

            # 9. Generate the structured screenplay.
            generated_content: ScreenplayGeneratedContent = (
                await self.screenplay_generator.generate(
                    project_name=project.name,
                    idea_title=idea.title,
                    idea_description=idea.description,
                    section_title=section_title,
                    section_summary=section_summary,
                    knowledge_context=knowledge_context,
                    previous_content_context=previous_content_context,
                    research_query=research.query if research else None,
                    research_result=research.result if research else None,
                )
            )

            # 10. Persist the generated screenplay.
            screenplay = self.screenplay_repository.create(
                project_id=project.id,
                idea_id=idea.id,
                user_id=user_id,
                section_index=data.section_index,
                section_title=section_title,
                title=generated_content.title,
                content=generated_content.content.model_dump(
                    mode="json"
                ),
            )

            if screenplay is None:
                raise ScreenplayGenerationError(
                    "Unable to persist the generated screenplay."
                )

            self.db.commit()
            self.db.refresh(screenplay)

            return screenplay

        except Exception:
            self.db.rollback()
            raise

    def get_by_id(
        self,
        screenplay_id: int,
        user_id: int,
    ) -> Screenplay:
        screenplay = self.screenplay_repository.get_by_id(
            screenplay_id=screenplay_id,
            user_id=user_id,
        )

        if screenplay is None:
            raise ScreenplayNotFoundError("Screenplay not found.")

        return screenplay

    def get_by_project_id(
        self,
        project_id: int,
        user_id: int,
    ) -> list[Screenplay]:
        project = self.project_repository.get_by_id(
            project_id=project_id,
            user_id=user_id,
        )

        if project is None:
            raise ProjectNotFoundError("Project not found.")

        return self.screenplay_repository.get_by_project_id(
            project_id=project_id,
            user_id=user_id,
        )

    def get_by_idea_id(
        self,
        idea_id: int,
        user_id: int,
    ) -> list[Screenplay]:
        idea = self.idea_repository.get_by_id(
            idea_id=idea_id,
            user_id=user_id,
        )

        if idea is None:
            raise IdeaNotFoundError("Idea not found.")

        return self.screenplay_repository.get_by_idea_id(
            idea_id=idea_id,
            user_id=user_id,
        )

    def update(
        self,
        screenplay_id: int,
        data: ScreenplayUpdate,
        user_id: int,
    ) -> Screenplay:
        try:
            screenplay = self.get_by_id(
                screenplay_id=screenplay_id,
                user_id=user_id,
            )

            fields_set = data.model_fields_set

            content = (
                data.content.model_dump(mode="json")
                if "content" in fields_set
                and data.content is not None
                else None
            )

            status = (
                data.status.value
                if data.status is not None
                else None
            )

            self.screenplay_repository.update(
                screenplay,
                title=data.title,
                content=content,
                status=status,
            )

            self.db.commit()
            self.db.refresh(screenplay)

            return screenplay

        except Exception:
            self.db.rollback()
            raise

    def delete(
        self,
        screenplay_id: int,
        user_id: int,
    ) -> None:
        try:
            screenplay = self.get_by_id(
                screenplay_id=screenplay_id,
                user_id=user_id,
            )

            self.screenplay_repository.delete(screenplay)
            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

    @staticmethod
    def _build_retrieval_queries(
        *,
        project_name: str,
        idea_title: str,
        idea_description: str,
        section_title: str,
        section_summary: str,
    ) -> list[str]:
        base_context = (
            f"Project: {project_name}\n"
            f"Idea: {idea_title}\n"
            f"Description: {idea_description}\n"
            f"Section: {section_title}\n"
            f"Section summary: {section_summary}"
        )

        return [
            (
                f"{base_context}\n\n"
                "Retrieve the most relevant historical and contextual "
                "information needed to develop this section."
            ),
            (
                f"{base_context}\n\n"
                "Retrieve specific historical events, conflicts, "
                "decisions, turning points, and important developments "
                "related to this section."
            ),
            (
                f"{base_context}\n\n"
                "Retrieve chronological information, historical causes, "
                "consequences, and connections between events."
            ),
            (
                f"{base_context}\n\n"
                "Retrieve relevant characters, factions, relationships, "
                "motivations, and their involvement in the events "
                "covered by this section."
            ),
        ]

    async def close(self) -> None:
        """Closes resources owned by this service."""

        if self._closed:
            return

        self._closed = True

        try:
            if self._owns_knowledge_retriever:
                await self.knowledge_retriever.close()
        finally:
            if self._owns_screenplay_generator:
                await self.screenplay_generator.generator.close()
