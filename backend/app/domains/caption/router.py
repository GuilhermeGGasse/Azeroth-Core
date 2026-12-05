from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.connection import get_db
from app.domains.caption.schema import (
    CaptionGenerationCreate,
    CaptionGenerationResponse,
    CaptionGenerationListResponse,
)
from app.domains.caption.service import (
    CaptionVoiceGenerationNotFoundError,
    CaptionVoiceNotCompletedError,
    CaptionAudioFileNotFoundError,
    CaptionGenerationNotFoundError,
    CaptionGenerationCreationError,
    CaptionService,
    CaptionScreenplayNotFoundError,
    CaptionExportNotReadyError,
)
from app.users.user import User

from fastapi.responses import StreamingResponse


router = APIRouter(
    prefix="/caption",
    tags=["Caption"],
)


# ----------------------------------------------------------------------
# Dependencies
# ----------------------------------------------------------------------


def get_caption_service(
    db: Session = Depends(get_db),
) -> CaptionService:
    return CaptionService(db)


# ----------------------------------------------------------------------
# Generation
# ----------------------------------------------------------------------


@router.post(
    "/generate",
    response_model=CaptionGenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_caption_generation(
    data: CaptionGenerationCreate,
    service: CaptionService = Depends(get_caption_service),
    current_user: User = Depends(get_current_user),
):
    try:
        return service.create(
            data=data,
            user_id=current_user.id,
        )

    except CaptionVoiceGenerationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Voice generation not found.",
        ) from exc

    except CaptionVoiceNotCompletedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Voice generation is not completed.",
        ) from exc

    except CaptionAudioFileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generated audio file not found.",
        ) from exc

    except CaptionGenerationCreationError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create caption generation.",
        ) from exc



# ----------------------------------------------------------------------
# Export
# ----------------------------------------------------------------------


@router.get(
    "/screenplay/{screenplay_id}/export",
    response_class=StreamingResponse,
)
def export_screenplay_captions(
    screenplay_id: int,
    service: CaptionService = Depends(get_caption_service),
    current_user: User = Depends(get_current_user),
):
    try:
        archive = service.export_by_screenplay_id(
            screenplay_id=screenplay_id,
            user_id=current_user.id,
        )

        return StreamingResponse(
            content=archive,
            media_type="application/zip",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="screenplay-{screenplay_id}-captions.zip"'
                )
            },
        )

    except CaptionScreenplayNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenplay not found.",
        ) from exc

    except CaptionExportNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No completed captions available for export.",
        ) from exc

# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


@router.get(
    "/voice/{voice_generation_id}",
    response_model=CaptionGenerationListResponse,
)
def get_caption_generations_by_voice(
    voice_generation_id: int,
    service: CaptionService = Depends(get_caption_service),
    current_user: User = Depends(get_current_user),
):
    try:
        generations = service.get_by_voice_generation_id(
            voice_generation_id=voice_generation_id,
            user_id=current_user.id,
        )

        return CaptionGenerationListResponse(
            generations=generations,
        )

    except CaptionVoiceGenerationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Voice generation not found.",
        ) from exc


@router.get(
    "/{generation_id}",
    response_model=CaptionGenerationResponse,
)
def get_caption_generation(
    generation_id: int,
    service: CaptionService = Depends(get_caption_service),
    current_user: User = Depends(get_current_user),
):
    try:
        return service.get_by_id(
            generation_id=generation_id,
            user_id=current_user.id,
        )

    except CaptionGenerationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Caption generation not found.",
        ) from exc
