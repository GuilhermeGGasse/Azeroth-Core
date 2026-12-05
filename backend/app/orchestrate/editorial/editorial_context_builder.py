
from app.domains.screenplays.screenplay import Screenplay


class EditorialContextBuilder:
    """
    Builds a narrative continuity context from previously generated
    screenplay sections.
    """

    def build(
        self,
        screenplays: list[Screenplay],
        current_section_index: int,
    ) -> str:
        """
        Builds a textual context using only sections preceding
        the section currently being generated.

        When multiple versions exist for a section, the most
        recent one is selected. The repository ordering guarantees
        that the latest version appears first.
        """

        if current_section_index <= 0 or not screenplays:
            return ""

        latest_by_section: dict[int, Screenplay] = {}

        for screenplay in screenplays:
            section_index = screenplay.section_index

            if section_index >= current_section_index:
                continue

            if section_index not in latest_by_section:
                latest_by_section[section_index] = screenplay

        if not latest_by_section:
            return ""

        sections = sorted(
            latest_by_section.values(),
            key=lambda screenplay: screenplay.section_index,
        )

        context_sections = []

        for screenplay in sections:
            content = screenplay.content or {}
            blocks = content.get("blocks", [])

            if not isinstance(blocks, list):
                continue

            narrations = [
                block["narration"].strip()
                for block in blocks
                if isinstance(block, dict)
                and isinstance(block.get("narration"), str)
                and block["narration"].strip()
            ]

            if not narrations:
                continue

            section_context = (
                f"Chapter {screenplay.section_index + 1}: "
                f"{screenplay.section_title}\n"
                f"Screenplay title: {screenplay.title}\n\n"
                + "\n\n".join(narrations)
            )

            context_sections.append(section_context)

        return "\n\n---\n\n".join(context_sections)
