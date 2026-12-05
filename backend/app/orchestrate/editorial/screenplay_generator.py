
from app.domains.screenplays.schemas import ScreenplayGeneratedContent
from app.orchestrate.generation.generator import Generator
from app.orchestrate.generation.screenplay_prompt_builder import (
    ScreenplayPromptBuilder,
)


class ScreenplayGenerator:
    def __init__(
        self,
        generator: Generator,
        prompt_builder: ScreenplayPromptBuilder | None = None,
    ):
        self.generator = generator
        self.prompt_builder = prompt_builder or ScreenplayPromptBuilder()

    async def generate(
        self,
        *,
        project_name: str,
        idea_title: str,
        idea_description: str,
        section_title: str,
        section_summary: str,
        knowledge_context: str,
        previous_content_context: str = "",
        research_query: str | None = None,
        research_result: str | None = None,
    ) -> ScreenplayGeneratedContent:
        messages = self.prompt_builder.build(
            project_name=project_name,
            idea_title=idea_title,
            idea_description=idea_description,
            section_title=section_title,
            section_summary=section_summary,
            knowledge_context=knowledge_context,
            previous_content_context=previous_content_context,
            research_query=research_query,
            research_result=research_result,
        )

        return await self.generator.generate_structured(
            messages=messages,
            response_format=ScreenplayGeneratedContent,
        )
