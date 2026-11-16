
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ResearchStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ResearchCreate(BaseModel):
    project_id: int = Field(gt=0)
    query: str = Field(min_length=1)

    model_config = ConfigDict(str_strip_whitespace=True)


class ResearchUpdate(BaseModel):
    result: str | None = None
    status: ResearchStatus | None = None

    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        return self


class ResearchResponse(BaseModel):
    id: int
    project_id: int
    query: str
    result: str | None
    status: ResearchStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
