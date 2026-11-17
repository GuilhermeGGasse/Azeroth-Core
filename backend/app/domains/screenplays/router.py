
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.connection import get_db
from app.domains.screenplays.schemas import (
    ScreenplayCreate,
    ScreenplayResponse,
    ScreenplayUpdate,
)
from app.domains.screenplays.service import (
    IdeaNotFoundError,
    InvalidIdeaSectionError,
    ProjectNotFoundError,
    ResearchNotCompletedError,
    ScreenplayGenerationError,
    ScreenplayNotFoundError,
    ScreenplayService,
)
from app.users.user import User


router = APIRouter(
    prefix="/screenplays",
    tags=["Screenplays"],
)


# ----------------------------------------------------------------------
# Dependencies
# ----------------------------------------------------------------------


async def get_screenplay_service(
    db: Session = Depends(get_db),
):
    service = ScreenplayService(db)

    try:
        yield service
    finally:
        await service.close()


# ----------------------------------------------------------------------
# Generation
# ----------------------------------------------------------------------


@router.post(
    "/generate",
    response_model=ScreenplayResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_screenplay(
    data: ScreenplayCreate,
    service: ScreenplayService = Depends(get_screenplay_service),
    current_user: User = Depends(get_current_user),
):
    try:
        return await service.generate(
            data=data,
            user_id=current_user.id,
        )

    except ProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        ) from exc

    except IdeaNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Idea not found.",
        ) from exc

    except InvalidIdeaSectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except ResearchNotCompletedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except ScreenplayGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Screenplay generation failed.",
        ) from exc


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


@router.get(
    "/project/{project_id}",
    response_model=list[ScreenplayResponse],
)
def get_screenplays_by_project(
    project_id: int,
    service: ScreenplayService = Depends(get_screenplay_service),
    current_user: User = Depends(get_current_user),
):
    try:
        return service.get_by_project_id(
            project_id=project_id,
            user_id=current_user.id,
        )

    except ProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        ) from exc


@router.get(
    "/idea/{idea_id}",
    response_model=list[ScreenplayResponse],
)
def get_screenplays_by_idea(
    idea_id: int,
    service: ScreenplayService = Depends(get_screenplay_service),
    current_user: User = Depends(get_current_user),
):
    try:
        return service.get_by_idea_id(
            idea_id=idea_id,
            user_id=current_user.id,
        )

    except IdeaNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Idea not found.",
        ) from exc


@router.get(
    "/{screenplay_id}",
    response_model=ScreenplayResponse,
)
def get_screenplay(
    screenplay_id: int,
    service: ScreenplayService = Depends(get_screenplay_service),
    current_user: User = Depends(get_current_user),
):
    try:
        return service.get_by_id(
            screenplay_id=screenplay_id,
            user_id=current_user.id,
        )

    except ScreenplayNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenplay not found.",
        ) from exc


# ----------------------------------------------------------------------
# Update
# ----------------------------------------------------------------------


@router.patch(
    "/{screenplay_id}",
    response_model=ScreenplayResponse,
)
def update_screenplay(
    screenplay_id: int,
    data: ScreenplayUpdate,
    service: ScreenplayService = Depends(get_screenplay_service),
    current_user: User = Depends(get_current_user),
):
    try:
        return service.update(
            screenplay_id=screenplay_id,
            data=data,
            user_id=current_user.id,
        )

    except ScreenplayNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenplay not found.",
        ) from exc


# ----------------------------------------------------------------------
# Deletion
# ----------------------------------------------------------------------


@router.delete(
    "/{screenplay_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_screenplay(
    screenplay_id: int,
    service: ScreenplayService = Depends(get_screenplay_service),
    current_user: User = Depends(get_current_user),
):
    try:
        service.delete(
            screenplay_id=screenplay_id,
            user_id=current_user.id,
        )

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except ScreenplayNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Screenplay not found.",
        ) from exc
