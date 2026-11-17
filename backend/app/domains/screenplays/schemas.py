
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ScreenplayStatus(str, Enum):
    GENERATED = "generated"
    SAVED = "saved"
    DISCARDED = "discarded"


class ScreenplayBlock(BaseModel):
    index: int = Field(ge=0)
    title: str = Field(min_length=1)
    narration: str = Field(min_length=1)
    visual_direction: str = Field(min_length=1)

    model_config = ConfigDict(str_strip_whitespace=True)


class ScreenplayContent(BaseModel):
    blocks: list[ScreenplayBlock] = Field(min_length=1)

    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="after")
    def validate_block_indexes(self):
        indexes = [block.index for block in self.blocks]

        if len(indexes) != len(set(indexes)):
            raise ValueError("Screenplay block indexes must be unique.")

        if indexes != list(range(len(self.blocks))):
            raise ValueError(
                "Screenplay block indexes must be sequential, starting at zero."
            )

        return self


class ScreenplayCreate(BaseModel):
    project_id: int = Field(gt=0)
    idea_id: int = Field(gt=0)
    section_index: int = Field(ge=0)


class ScreenplayUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    content: ScreenplayContent | None = None
    status: ScreenplayStatus | None = None

    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="after")
    def validate_update(self):
        fields = self.model_fields_set

        if not fields:
            raise ValueError("At least one field must be provided.")

        if "title" in fields and self.title is None:
            raise ValueError("Title cannot be null.")

        if "content" in fields and self.content is None:
            raise ValueError("Content cannot be null.")

        if "status" in fields and self.status is None:
            raise ValueError("Status cannot be null.")

        return self


class ScreenplayResponse(BaseModel):
    id: int
    project_id: int
    idea_id: int
    section_index: int
    section_title: str
    title: str
    content: ScreenplayContent
    status: ScreenplayStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ScreenplayGeneratedContent(BaseModel):
    title: str = Field(min_length=1)
    content: ScreenplayContent

    model_config = ConfigDict(str_strip_whitespace=True)