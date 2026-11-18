
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class VoiceGenerationStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class VoiceGenerationCreate(BaseModel):
    screenplay_id: int = Field(gt=0)
    block_index: int = Field(ge=0)
    provider: str = Field(min_length=1, max_length=50)
    model: str = Field(min_length=1, max_length=100)
    voice_id: str = Field(min_length=1, max_length=100)
    language: str = Field(default="Portuguese", max_length=50)

    model_config = ConfigDict(str_strip_whitespace=True)


class VoiceGenerationResponse(BaseModel):
    id: int
    screenplay_id: int
    block_index: int
    provider: str
    model: str
    voice_id: str
    language: str
    source_text: str
    status: VoiceGenerationStatus
    audio_path: str | None
    audio_format: str
    sample_rate: int | None
    duration: float | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class VoiceGenerationListResponse(BaseModel):
    generations: list[VoiceGenerationResponse]

    model_config = ConfigDict(from_attributes=True)
