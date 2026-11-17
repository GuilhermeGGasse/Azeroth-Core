
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class IdeaDurationMinutes(int, Enum):
    TEN = 10
    THIRTY = 30


class IdeaStatus(str, Enum):
    GENERATED = "generated"
    SAVED = "saved"
    DISCARDED = "discarded"


class IdeaGenerationSource(str, Enum):
    RESEARCH_BASED = "research_based"
    PROJECT_BASED = "project_based"


class IdeaSection(BaseModel):
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)

    model_config = ConfigDict(
        str_strip_whitespace=True,
    )


class IdeaGenerate(BaseModel):
    project_id: int = Field(gt=0)
    research_id: int | None = Field(default=None, gt=0)
    generation_prompt: str | None = Field(
        default=None,
        min_length=1,
    )

    model_config = ConfigDict(
        str_strip_whitespace=True,
    )


class IdeaGeneratedContent(BaseModel):
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    duration_minutes: IdeaDurationMinutes
    editorial_rationale: str = Field(min_length=1)
    sections: list[IdeaSection] = Field(min_length=1)

    model_config = ConfigDict(
        str_strip_whitespace=True,
    )


class IdeaUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    description: str | None = Field(default=None, min_length=1)
    duration_minutes: IdeaDurationMinutes | None = None
    editorial_rationale: str | None = Field(
        default=None,
        min_length=1,
    )
    status: IdeaStatus | None = None

    model_config = ConfigDict(
        str_strip_whitespace=True,
    )

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        for field in (
            "title",
            "description",
            "duration_minutes",
            "editorial_rationale",
            "status",
        ):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")

        return self


class IdeaResponse(BaseModel):
    id: int
    project_id: int
    research_id: int | None
    title: str
    description: str
    duration_minutes: IdeaDurationMinutes
    editorial_rationale: str
    sections: list[IdeaSection]
    generation_source: IdeaGenerationSource
    status: IdeaStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )
