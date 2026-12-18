from typing import Annotated

from fastapi import Depends, Query

from app.api.deps import AdminUser, DB, WriteUser, require_admin
from app.api.router import api_router
from app.schemas.auth import UserPublic
from app.schemas.common import RecordId
from app.schemas.social import AccountStatusDTO
from app.schemas.training import BaseListQuery, ExerciseDTO, ExerciseInputDTO, ExercisePatchDTO
from app.services.admin_service import AdminService


router = api_router()


@router.get("/admin/users", response_model=list[UserPublic])
def list_users_route(ctx: AdminUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return AdminService(db).list_users(ctx)


@router.patch("/admin/users/{id}/status", response_model=UserPublic, dependencies=[Depends(require_admin)])
def set_user_status_route(id: RecordId, dto: AccountStatusDTO, ctx: WriteUser, db: DB,
                          query: Annotated[BaseListQuery, Query()]):
    return AdminService(db).set_user_status(ctx, id, dto)


@router.post("/admin/exercises", status_code=201, response_model=ExerciseDTO, dependencies=[Depends(require_admin)])
def create_exercise_route(dto: ExerciseInputDTO, ctx: WriteUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return AdminService(db).create_exercise(ctx, dto)


@router.patch("/admin/exercises/{id}", response_model=ExerciseDTO, dependencies=[Depends(require_admin)])
def update_exercise_route(id: RecordId, patch: ExercisePatchDTO, ctx: WriteUser, db: DB,
                          query: Annotated[BaseListQuery, Query()]):
    return AdminService(db).update_exercise(ctx, id, patch)
