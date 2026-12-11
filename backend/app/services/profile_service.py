from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.repositories.users import UsersRepository
from app.schemas.auth import AuthContext, MeDTO, ProfileDTO, ProfilePatchDTO


class ProfileService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UsersRepository(db)

    def get_me(self, ctx: AuthContext) -> MeDTO:
        pair = self.users.get_me(ctx.user_id)
        if pair is None:
            raise DomainError("INTERNAL_ERROR")
        user, profile = pair
        return MeDTO(id=user.id, email=user.email, role=user.role, **ProfileDTO.model_validate(profile).model_dump())

    def update_profile(self, ctx: AuthContext, patch: ProfilePatchDTO) -> ProfileDTO:
        profile = self.users.lock_profile(ctx.user_id)
        if profile is None:
            raise DomainError("INTERNAL_ERROR")
        for name, value in patch.model_dump(exclude_unset=True).items():
            setattr(profile, name, value)
        self.db.flush()
        result = ProfileDTO.model_validate(profile)
        self.db.commit()
        return result
