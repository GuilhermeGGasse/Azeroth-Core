
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.connection import get_db
from app.domains.ideas.schemas import (
    IdeaGenerate,
    IdeaResponse,
    IdeaUpdate,
)
from app.domains.ideas.service import (
    IdeaNotFoundError,
    IdeaService,
    ProjectNotFoundError,
    ResearchNotCompletedError,
    ResearchNotFoundError,
)
from app.users.user import User


router = APIRouter(
    tags=["Ideas"],
)


# ----------------------------------------------------------------------
# Generation
# ----------------------------------------------------------------------


@router.post(
    "/ideas/generate",
    response_model=IdeaResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_idea(
    data: IdeaGenerate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = IdeaService(db)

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

    except ResearchNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research not found.",
        ) from exc

    except ResearchNotCompletedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


@router.get(
    "/ideas/{idea_id}",
    response_model=IdeaResponse,
)
def get_idea(
    idea_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = IdeaService(db)

    try:
        return service.get_by_id(
            idea_id=idea_id,
            user_id=current_user.id,
        )

    except IdeaNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Idea not found.",
        ) from exc


@router.get(
    "/projects/{project_id}/ideas",
    response_model=list[IdeaResponse],
)
def get_ideas_by_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = IdeaService(db)

    return service.get_by_project_id(
        project_id=project_id,
        user_id=current_user.id,
    )


# ----------------------------------------------------------------------
# Update
# ----------------------------------------------------------------------


@router.patch(
    "/ideas/{idea_id}",
    response_model=IdeaResponse,
)
def update_idea(
    idea_id: int,
    data: IdeaUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = IdeaService(db)

    try:
        return service.update(
            idea_id=idea_id,
            data=data,
            user_id=current_user.id,
        )

    except IdeaNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Idea not found.",
        ) from exc


# ----------------------------------------------------------------------
# Deletion
# ----------------------------------------------------------------------


@router.delete(
    "/ideas/{idea_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_idea(
    idea_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = IdeaService(db)

    try:
        service.delete(
            idea_id=idea_id,
            user_id=current_user.id,
        )

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    except IdeaNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Idea not found.",
        ) from exc
