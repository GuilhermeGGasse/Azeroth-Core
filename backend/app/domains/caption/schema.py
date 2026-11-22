
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CaptionGenerationStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class CaptionSegment(BaseModel):
    index: int = Field(ge=0)
    text: str = Field(min_length=1)
    start: float = Field(ge=0)
    end: float = Field(gt=0)

    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="after")
    def validate_timestamps(self):
        if self.end <= self.start:
            raise ValueError("Segment end must be greater than start.")

        return self


class CaptionSegments(BaseModel):
    segments: list[CaptionSegment] = Field(default_factory=list)

    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="after")
    def validate_segment_indexes(self):
        indexes = [segment.index for segment in self.segments]

        if len(indexes) != len(set(indexes)):
            raise ValueError("Caption segment indexes must be unique.")

        if indexes != list(range(len(self.segments))):
            raise ValueError(
                "Caption segment indexes must be sequential, starting at zero."
            )

        return self


class CaptionGenerationCreate(BaseModel):
    voice_generation_id: int = Field(gt=0)


class CaptionGenerationResponse(BaseModel):
    id: int
    voice_generation_id: int
    segments: list[CaptionSegment]
    status: CaptionGenerationStatus
    attempts: int
    started_at: datetime | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class CaptionGenerationListResponse(BaseModel):
    generations: list[CaptionGenerationResponse]

    model_config = ConfigDict(from_attributes=True)
