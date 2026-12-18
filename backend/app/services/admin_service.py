from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.repositories.training import TrainingRepository
from app.repositories.users import UsersRepository
from app.schemas.auth import AuthContext, UserPublic
from app.schemas.social import AccountStatusDTO
from app.schemas.training import ExerciseDTO, ExerciseInputDTO, ExercisePatchDTO


def check_admin(ctx: AuthContext) -> None:
    if ctx.role != "admin":
        raise DomainError("FORBIDDEN")


class AdminService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UsersRepository(db)
        self.training = TrainingRepository(db)

    def list_users(self, ctx: AuthContext) -> list[UserPublic]:
        check_admin(ctx)
        return [UserPublic.model_validate(row) for row in self.users.list_users()]

    def set_user_status(self, ctx: AuthContext, id: int, dto: AccountStatusDTO) -> UserPublic:
        check_admin(ctx)
        if id == ctx.user_id:
            raise DomainError("FORBIDDEN")
        try:
            target = self.users.lock_user(id)
            if target is None:
                raise DomainError("NOT_FOUND")
            # Older blocked accounts may still have active sessions.
            if dto.is_blocked or target.is_blocked:
                self.users.revoke_user_sessions(id)
            target.is_blocked = dto.is_blocked
            result = UserPublic.model_validate(target)
            self.db.commit()
            return result
        except Exception:
            self.db.rollback()
            raise

    def create_exercise(self, ctx: AuthContext, dto: ExerciseInputDTO) -> ExerciseDTO:
        check_admin(ctx)
        with self.training.transaction():
            return ExerciseDTO.model_validate(self.training.insert_exercise(dto))

    def update_exercise(self, ctx: AuthContext, id: int, patch: ExercisePatchDTO) -> ExerciseDTO:
        check_admin(ctx)
        with self.training.transaction():
            exercise = self.training.lock_exercise(id)
            if exercise is None:
                raise DomainError("NOT_FOUND")
            for field, value in patch.model_dump(exclude_unset=True).items():
                setattr(exercise, field, value)
            return ExerciseDTO.model_validate(exercise)
