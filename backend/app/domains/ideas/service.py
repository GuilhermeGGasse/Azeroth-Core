
import logging

from sqlalchemy.orm import Session

from app.domains.ideas.idea import Idea
from app.domains.ideas.repository import IdeaRepository
from app.domains.ideas.schemas import (
    IdeaGenerate,
    IdeaGenerationSource,
    IdeaUpdate,
)
from app.domains.projects.repository import ProjectRepository
from app.domains.researches.repository import ResearchRepository
from app.orchestrate.context.context_builder import ContextBuilder
from app.orchestrate.editorial.idea_generator import IdeaGenerator
from app.orchestrate.generation.generator import Generator
from app.orchestrate.retrieval.knowledge_retriever import KnowledgeRetriever

logger = logging.getLogger("azeroth_core.idea_retrieval")
logger.setLevel(logging.INFO)
logger.propagate = False

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "\n[IDEA RETRIEVAL] %(asctime)s - %(message)s"
        )
    )
    logger.addHandler(handler)


class ProjectNotFoundError(Exception):
    """Raised when a project does not exist or is not accessible."""


class ResearchNotFoundError(Exception):
    """Raised when a research does not exist or is not accessible."""


class ResearchNotCompletedError(Exception):
    """Raised when a research is not completed or has no result."""


class IdeaNotFoundError(Exception):
    """Raised when an idea does not exist or is not accessible."""


class IdeaService:
    def __init__(
        self,
        db: Session,
        knowledge_retriever: KnowledgeRetriever | None = None,
        context_builder: ContextBuilder | None = None,
        idea_generator: IdeaGenerator | None = None,
    ):
        self.db = db

        self.project_repository = ProjectRepository(db)
        self.research_repository = ResearchRepository(db)
        self.idea_repository = IdeaRepository(db)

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

        self._owns_idea_generator = idea_generator is None
        self.idea_generator = (
            idea_generator
            if idea_generator is not None
            else IdeaGenerator(generator=Generator())
        )

        self._closed = False

    async def generate(
        self,
        data: IdeaGenerate,
        user_id: int,
    ) -> Idea:
        """
        Generates and persists one editorial idea.

        Research-based generation requires a completed research
        belonging to the specified project and user.
        """

        if self._closed:
            raise RuntimeError("IdeaService is already closed.")

        try:
            # 1. Validate project ownership.
            project = self.project_repository.get_by_id(
                project_id=data.project_id,
                user_id=user_id,
            )

            if project is None:
                raise ProjectNotFoundError("Project not found.")

            research = None

            # 2. Validate optional research.
            if data.research_id is not None:
                research = self.research_repository.get_by_id(
                    research_id=data.research_id,
                    user_id=user_id,
                )

                if research is None or research.project_id != project.id:
                    raise ResearchNotFoundError("Research not found.")

                # 3. Require completed research with a result.
                if (
                    research.status != "completed"
                    or not isinstance(research.result, str)
                    or not research.result.strip()
                ):
                    raise ResearchNotCompletedError(
                        "Research must be completed and have a result."
                    )

            # 4. Build complementary retrieval queries.
            retrieval_queries = self._build_retrieval_queries(
                project_name=project.name,
                research_query=research.query if research else None,
                generation_prompt=data.generation_prompt,
            )
            
            logger.info(
                "\n%s\nRETRIEVAL QUERIES\n%s",
                "=" * 80,
                "\n\n".join(
                    f"[QUERY {index}]\n{query}"
                    for index, query in enumerate(retrieval_queries, start=1)
                ),
            )

            # 5. Retrieve Warcraft knowledge.
            retrieved_chunks = await self.knowledge_retriever.retrieve_many(
                retrieval_queries,
                top_k=8,
            )
            
            logger.info(
                "\n%s\nRETRIEVED CHUNKS: %s\n%s",
                "=" * 80,
                len(retrieved_chunks),
                "=" * 80,
            )

            for index, chunk in enumerate(retrieved_chunks, start=1):
                logger.info(
                    "\n[CHUNK %s]\n"
                    "Chunk ID: %s\n"
                    "Revision ID: %s\n"
                    "Source: %s\n"
                    "Source key: %s\n"
                    "Section: %s\n"
                    "Similarity: %.4f\n"
                    "URL: %s\n"
                    "Content:\n%s",
                    index,
                    chunk.chunk_id,
                    chunk.revision_id,
                    chunk.source_title,
                    chunk.source_key,
                    " > ".join(chunk.section_path) or "Not specified",
                    chunk.similarity,
                    chunk.source_url or "Not available",
                    chunk.content,
                )

            # 6. Build the editorial knowledge context.
            knowledge_context = self.context_builder.build(
                retrieved_chunks
            )
            
            logger.info(
                "\n%s\nFINAL KNOWLEDGE CONTEXT\n%s\n%s",
                "=" * 80,
                knowledge_context,
                "=" * 80,
            )

            # 7. Generate the structured idea.
            generated_content = await self.idea_generator.generate(
                project_name=project.name,
                knowledge_context=knowledge_context,
                research_query=research.query if research else None,
                research_result=research.result if research else None,
                generation_prompt=data.generation_prompt,
            )

            # 8. Determine the generation source.
            generation_source = (
                IdeaGenerationSource.RESEARCH_BASED
                if research is not None
                else IdeaGenerationSource.PROJECT_BASED
            )

            # 9. Persist the generated idea.
            idea = self.idea_repository.create(
                project_id=project.id,
                research_id=research.id if research else None,
                user_id=user_id,
                title=generated_content.title,
                description=generated_content.description,
                duration_minutes=generated_content.duration_minutes.value,
                editorial_rationale=generated_content.editorial_rationale,
                generation_source=generation_source.value,
                sections=[
                    section.model_dump()
                    for section in generated_content.sections
                ],
            )

            if idea is None:
                raise RuntimeError(
                    "Unable to persist the generated idea."
                )

            self.db.commit()
            self.db.refresh(idea)

            return idea

        except Exception:
            self.db.rollback()
            raise

    @staticmethod
    def _build_retrieval_query(
        project_name: str,
        research_query: str | None,
        generation_prompt: str | None,
    ) -> str:
        """Builds the query used to retrieve relevant Warcraft knowledge."""

        parts = [project_name]

        if research_query:
            parts.append(research_query)

        if generation_prompt:
            parts.append(generation_prompt)

        return "\n".join(parts)
    
    @classmethod
    def _build_retrieval_queries(
        cls,
        project_name: str,
        research_query: str | None,
        generation_prompt: str | None,
    ) -> list[str]:
        """
        Builds complementary queries to retrieve broader editorial
        knowledge about the requested subject.
        """

        base_query = cls._build_retrieval_query(
            project_name=project_name,
            research_query=research_query,
            generation_prompt=generation_prompt,
        )

        return [
            base_query,
            (
                f"{base_query}\n"
                "Historical origins and background, initial circumstances, "
                "founding events and early development."
            ),
            (
                f"{base_query}\n"
                "Chronological history, major events, conflicts, "
                "turning points, important decisions, causes and consequences."
            ),
            (
                f"{base_query}\n"
                "Important characters, factions, relationships, motivations, "
                "roles and their influence on the historical events."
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
            if self._owns_idea_generator:
                await self.idea_generator.generator.close()

    def get_by_id(
        self,
        idea_id: int,
        user_id: int,
    ) -> Idea:
        """Retrieves an idea belonging to the specified user."""

        if self._closed:
            raise RuntimeError("IdeaService is already closed.")

        idea = self.idea_repository.get_by_id(
            idea_id=idea_id,
            user_id=user_id,
        )

        if idea is None:
            raise IdeaNotFoundError("Idea not found.")

        return idea

    def get_by_project_id(
        self,
        project_id: int,
        user_id: int,
    ) -> list[Idea]:
        """Retrieves all ideas belonging to an accessible project."""

        if self._closed:
            raise RuntimeError("IdeaService is already closed.")

        return self.idea_repository.get_by_project_id(
            project_id=project_id,
            user_id=user_id,
        )

    def update(
        self,
        idea_id: int,
        data: IdeaUpdate,
        user_id: int,
    ) -> Idea:
        """Updates an idea belonging to the specified user."""

        if self._closed:
            raise RuntimeError("IdeaService is already closed.")

        try:
            idea = self.get_by_id(
                idea_id=idea_id,
                user_id=user_id,
            )

            update_data = data.model_dump(exclude_unset=True)

            if "duration_minutes" in update_data:
                update_data["duration_minutes"] = (
                    update_data["duration_minutes"].value
                )

            if "status" in update_data:
                update_data["status"] = update_data["status"].value

            updated_idea = self.idea_repository.update(
                idea,
                **update_data,
            )

            self.db.commit()
            self.db.refresh(updated_idea)

            return updated_idea

        except Exception:
            self.db.rollback()
            raise

    def delete(
        self,
        idea_id: int,
        user_id: int,
    ) -> None:
        """Deletes an idea belonging to the specified user."""

        if self._closed:
            raise RuntimeError("IdeaService is already closed.")

        try:
            idea = self.get_by_id(
                idea_id=idea_id,
                user_id=user_id,
            )

            self.idea_repository.delete(idea)
            self.db.commit()

        except Exception:
            self.db.rollback()
            raise
