
from app.domains.ideas.schemas import IdeaGeneratedContent
from app.orchestrate.generation.generator import Generator
from app.orchestrate.generation.idea_prompt_builder import (
    IdeaPromptBuilder,
)


class IdeaGenerator:
    """
    Coordinates structured editorial idea generation.
    """

    def __init__(
        self,
        generator: Generator,
        prompt_builder: IdeaPromptBuilder | None = None,
    ):
        self.generator = generator
        self.prompt_builder = prompt_builder or IdeaPromptBuilder()

    async def generate(
        self,
        project_name: str,
        knowledge_context: str,
        research_query: str | None = None,
        research_result: str | None = None,
        generation_prompt: str | None = None,
    ) -> IdeaGeneratedContent:
        """
        Generates one structured editorial idea.

        Args:
            project_name: Name of the project.
            knowledge_context: Retrieved Warcraft knowledge.
            research_query: Original research query, if available.
            research_result: Research result, if available.
            generation_prompt: Additional user guidance.

        Returns:
            A validated IdeaGeneratedContent instance.
        """

        messages = self.prompt_builder.build(
            project_name=project_name,
            knowledge_context=knowledge_context,
            research_query=research_query,
            research_result=research_result,
            generation_prompt=generation_prompt,
        )

        return await self.generator.generate_structured(
            messages=messages,
            response_format=IdeaGeneratedContent,
        )
