from typing import Annotated

from fastapi import Query, Response

from app.api.deps import CurrentUser, DB, WriteUser
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.training import (BaseListQuery, ProgramCreateDTO, ProgramDTO, ProgramExerciseInput,
                                  ProgramExercisePatchDTO, ProgramListItemDTO, ProgramPatchDTO, RecordId)
from app.services.training_service import TrainingService


router = api_router()
delete_router = api_router()


@router.get("/programs", response_model=list[ProgramListItemDTO])
def list_programs_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return TrainingService(TrainingRepository(db)).list_programs(ctx)


@router.post("/programs", status_code=201, response_model=ProgramDTO)
def create_program_route(dto: ProgramCreateDTO, ctx: WriteUser, db: DB):
    return TrainingService(TrainingRepository(db)).create_program(ctx, dto)


@router.get("/programs/{program_id}", response_model=ProgramDTO)
def get_program_route(program_id: RecordId, ctx: CurrentUser, db: DB):
    return TrainingService(TrainingRepository(db)).get_program(ctx, program_id)


@router.patch("/programs/{program_id}", response_model=ProgramDTO)
def update_program_route(program_id: RecordId, patch: ProgramPatchDTO, ctx: WriteUser, db: DB):
    return TrainingService(TrainingRepository(db)).update_program(ctx, program_id, patch)


@delete_router.delete("/programs/{program_id}", status_code=204)
def delete_program_route(program_id: RecordId, ctx: WriteUser, db: DB,
                         query: Annotated[BaseListQuery, Query()]) -> Response:
    TrainingService(TrainingRepository(db)).delete_program(ctx, program_id)
    return Response(status_code=204)


@router.post("/programs/{program_id}/exercises", status_code=201, response_model=ProgramDTO)
def add_program_exercise_route(program_id: RecordId, item: ProgramExerciseInput, ctx: WriteUser, db: DB):
    return TrainingService(TrainingRepository(db)).add_program_exercise(ctx, program_id, item)


@router.patch("/programs/{program_id}/exercises/{entry_id}", response_model=ProgramDTO)
def update_program_exercise_route(program_id: RecordId, entry_id: RecordId, patch: ProgramExercisePatchDTO,
                                  ctx: WriteUser, db: DB):
    return TrainingService(TrainingRepository(db)).update_program_exercise(ctx, program_id, entry_id, patch)


@router.delete("/programs/{program_id}/exercises/{entry_id}", response_model=ProgramDTO)
def remove_program_exercise_route(program_id: RecordId, entry_id: RecordId, ctx: WriteUser, db: DB):
    return TrainingService(TrainingRepository(db)).remove_program_exercise(ctx, program_id, entry_id)
