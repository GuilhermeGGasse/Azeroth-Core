
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.connection import get_db
from app.domains.voice.schema import (
    VoiceGenerationCreate,
    VoiceGenerationResponse,
    VoiceGenerationListResponse,
)
from app.domains.voice.service import (
    VoiceBlockNotFoundError,
    VoiceGenerationNotFoundError,
    VoiceScreenplayNotFoundError,
    InvalidVoiceBlockError,
    VoiceService,
)
from app.users.user import User


router = APIRouter(
    prefix="/voice",
    tags=["Voice"],
)


# ----------------------------------------------------------------------
# Dependencies
# ----------------------------------------------------------------------


def get_voice_service(
    db: Session = Depends(get_db),
):
    return VoiceService(db)


# ----------------------------------------------------------------------
# Generation
# ----------------------------------------------------------------------


@router.post(
    "/generate",
    response_model=VoiceGenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_voice_generation(
    data: VoiceGenerationCreate,
    service: VoiceService = Depends(get_voice_service),
    current_user: User = Depends(get_current_user),
):
    try:
        return service.create(
            data=data,
            user_id=current_user.id,
        )

    except VoiceScreenplayNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenplay not found.",
        ) from exc

    except VoiceBlockNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except InvalidVoiceBlockError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


@router.get(
    "/screenplay/{screenplay_id}",
    response_model=VoiceGenerationListResponse,
)
def get_voice_generations_by_screenplay(
    screenplay_id: int,
    service: VoiceService = Depends(get_voice_service),
    current_user: User = Depends(get_current_user),
):
    try:
        generations = service.get_by_screenplay_id(
            screenplay_id=screenplay_id,
            user_id=current_user.id,
        )

        return VoiceGenerationListResponse(
            generations=generations,
        )

    except VoiceScreenplayNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenplay not found.",
        ) from exc


@router.get(
    "/{generation_id}",
    response_model=VoiceGenerationResponse,
)
def get_voice_generation(
    generation_id: int,
    service: VoiceService = Depends(get_voice_service),
    current_user: User = Depends(get_current_user),
):
    try:
        return service.get_by_id(
            generation_id=generation_id,
            user_id=current_user.id,
        )

    except VoiceGenerationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Voice generation not found.",
        ) from exc
