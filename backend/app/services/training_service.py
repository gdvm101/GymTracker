from app.repositories.training import TrainingRepository
from app.schemas.auth import AuthContext
from app.schemas.training import ProgramListItemDTO, WorkoutListDTO


class TrainingService:
    def __init__(self, repository: TrainingRepository):
        self.repository = repository

    def list_programs(self, ctx: AuthContext) -> list[ProgramListItemDTO]:
        return [ProgramListItemDTO.model_validate(row) for row in self.repository.list_programs(ctx.user_id)]

    def list_workouts(self, ctx: AuthContext) -> WorkoutListDTO:
        return WorkoutListDTO(items=self.repository.list_workouts(ctx.user_id))
