
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.connection import get_db
from app.domains.researches.schemas import (
    ResearchCreate,
    ResearchResponse,
    ResearchUpdate,
)
from app.domains.researches.service import (
    InvalidResearchStatusTransitionError,
    ProjectNotFoundError,
    ResearchNotFoundError,
    ResearchService,
)
from app.users.user import User


router = APIRouter(
    prefix="/researches",
    tags=["Researches"],
)


# ----------------------------------------------------------------------
# Creation
# ----------------------------------------------------------------------


@router.post(
    "",
    response_model=ResearchResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_research(
    data: ResearchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ResearchService(db)

    try:
        return service.create(
            data=data,
            user_id=current_user.id,
        )

    except ProjectNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        ) from exc


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


@router.get(
    "/project/{project_id}",
    response_model=list[ResearchResponse],
)
def get_researches_by_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ResearchService(db)

    return service.get_by_project_id(
        project_id=project_id,
        user_id=current_user.id,
    )


@router.get(
    "/{research_id}",
    response_model=ResearchResponse,
)
def get_research(
    research_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ResearchService(db)

    try:
        return service.get_by_id(
            research_id=research_id,
            user_id=current_user.id,
        )

    except ResearchNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research not found.",
        ) from exc


# ----------------------------------------------------------------------
# Update
# ----------------------------------------------------------------------


@router.patch(
    "/{research_id}",
    response_model=ResearchResponse,
)
def update_research(
    research_id: int,
    data: ResearchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ResearchService(db)

    try:
        return service.update(
            research_id=research_id,
            data=data,
            user_id=current_user.id,
        )

    except ResearchNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research not found.",
        ) from exc

    except InvalidResearchStatusTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


# ----------------------------------------------------------------------
# Deletion
# ----------------------------------------------------------------------


@router.delete(
    "/{research_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_research(
    research_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ResearchService(db)

    try:
        service.delete(
            research_id=research_id,
            user_id=current_user.id,
        )

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except ResearchNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research not found.",
        ) from exc
