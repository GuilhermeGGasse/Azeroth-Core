
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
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
    VoiceGenerationCreationError,
    VoiceGenerationNotFoundError,
    VoiceScreenplayNotFoundError,
    VoiceAudioFileNotFoundError,
    VoiceAudioNotReadyError,
    InvalidVoiceBlockError,
    VoiceService,
)
from app.users.user import User

from fastapi.responses import FileResponse, StreamingResponse


router = APIRouter(
    prefix="/voice",
    tags=["Voice"],
)


# ----------------------------------------------------------------------
# Dependencies
# ----------------------------------------------------------------------


def get_voice_service(
    db: Session = Depends(get_db),
) -> VoiceService:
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
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
        
    except VoiceGenerationCreationError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create voice generation.",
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
    "/screenplay/{screenplay_id}/export",
    responses={
        200: {"description": "Voice generations exported successfully."},
        404: {"description": "Screenplay or audio file not found."},
        409: {"description": "No completed audio generations available."},
    },
)
def export_voice_generations(
    screenplay_id: int,
    service: VoiceService = Depends(get_voice_service),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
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
                    f'attachment; filename="screenplay-{screenplay_id}-voice.zip"'
                )
            },
        )

    except VoiceScreenplayNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenplay not found.",
        ) from exc

    except VoiceAudioFileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except VoiceAudioNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get(
    "/{generation_id}/audio",
    response_class=FileResponse,
    responses={
        404: {"description": "Voice generation or audio file not found."},
        409: {"description": "Voice generation is not completed."},
    },
)
def get_voice_generation_audio(
    generation_id: int,
    service: VoiceService = Depends(get_voice_service),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    try:
        audio_path = service.get_audio_path(
            generation_id=generation_id,
            user_id=current_user.id,
        )

        return FileResponse(
            path=audio_path,
            media_type="audio/wav",
            filename=f"voice-{generation_id}{audio_path.suffix or '.wav'}",
        )

    except VoiceGenerationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Voice generation not found.",
        ) from exc

    except VoiceAudioNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Voice generation is not completed.",
        ) from exc

    except VoiceAudioFileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generated audio file not found.",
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
