"""Editorial and technical guidelines for voice generation."""

DEFAULT_LANGUAGE = "Portuguese"

NARRATION_STYLE = (
    "Formal, serious, educational, and accessible.",
    "Clear diction and natural intonation.",
    "Moderate and consistent speaking pace.",
    "Natural pauses between sentences and ideas.",
    "No exaggerated emotion or theatrical delivery.",
    "No artificial enthusiasm or conversational improvisation.",
)

TEXT_PRESERVATION_RULES = (
    "Preserve the original narration text.",
    "Do not summarize, rewrite, or omit information.",
    "Preserve sentence order and paragraph structure.",
    "Do not add introductions, conclusions, or commentary.",
    "Preserve names, places, events, and terminology.",
)

PRONUNCIATION_GUIDELINES = (
    "Pronounce Warcraft names and terminology consistently.",
    "Preserve the original spelling of proper nouns.",
    "Avoid translating or adapting proper names.",
    "Use pronunciation appropriate to the selected language.",
    "Prioritize clarity when pronouncing unfamiliar terminology.",
)

AUDIO_GUIDELINES = (
    "Maintain consistent volume throughout the narration.",
    "Avoid abrupt changes in speaking pace.",
    "Avoid unnecessary silence at the beginning or end.",
    "Maintain intelligibility and natural speech rhythm.",
)


def build_voice_guidelines(language: str = DEFAULT_LANGUAGE) -> str:
    """Build a unified guideline prompt for compatible TTS providers."""

    if not language or not language.strip():
        raise ValueError("Voice language cannot be empty.")

    sections = {
        "Narration style": NARRATION_STYLE,
        "Text preservation": TEXT_PRESERVATION_RULES,
        "Pronunciation": PRONUNCIATION_GUIDELINES,
        "Audio production": AUDIO_GUIDELINES,
    }

    guidelines = [
        f"Language: {language.strip()}",
        "",
    ]

    for title, rules in sections.items():
        guidelines.append(f"{title}:")
        guidelines.extend(f"- {rule}" for rule in rules)
        guidelines.append("")

    return "\n".join(guidelines).strip()