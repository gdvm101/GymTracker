from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import DomainError
from app.db.models import BodyWeightMeasurement, Profile
from app.repositories.users import UsersRepository
from app.schemas.auth import (
    AuthContext, BodyWeightDTO, BodyWeightInputDTO, BodyWeightPatchDTO, MeDTO, ProfileDTO, ProfilePatchDTO,
    SettingsDTO, SettingsPatchDTO,
)
from app.schemas.statistics import DateRangeDTO


def app_today() -> date:
    return datetime.now(ZoneInfo(get_settings().app_tz)).date()


class ProfileService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UsersRepository(db)

    def get_me(self, ctx: AuthContext) -> MeDTO:
        row = self.users.get_me(ctx.user_id, weight_history=get_settings().feature_enabled("weight_history"))
        if row is None:
            raise DomainError("INTERNAL_ERROR")
        return MeDTO.model_validate(row)

    def get_settings(self, ctx: AuthContext) -> SettingsDTO:
        row = self.users.get_settings(ctx.user_id)
        return SettingsDTO.model_validate(row) if row is not None else SettingsDTO()

    def update_settings(self, ctx: AuthContext, patch: SettingsPatchDTO) -> SettingsDTO:
        changes = patch.model_dump(exclude_unset=True)
        try:
            row = self.users.upsert_settings(ctx.user_id, changes)
            result = SettingsDTO.model_validate(row)
            self.db.commit()
            return result
        except Exception:
            self.db.rollback()
            raise

    @contextmanager
    def _edit_profile(self, user_id: int) -> Iterator[Profile]:
        try:
            profile = self.users.lock_profile(user_id)
            if profile is None:
                raise DomainError("INTERNAL_ERROR")
            yield profile
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
            if constraint == "uq_body_weight_measurements_user_id_measured_on":
                raise DomainError("CONFLICT", field="measured_on") from exc
            raise
        except Exception:
            self.db.rollback()
            raise

    def update_profile(self, ctx: AuthContext, patch: ProfilePatchDTO) -> ProfileDTO:
        with self._edit_profile(ctx.user_id) as profile:
            changes = patch.model_dump(exclude_unset=True)
            if get_settings().feature_enabled("weight_history"):
                weight = changes.get("current_weight")
                if weight is not None:
                    self.users.upsert_weight(ctx.user_id, app_today(), weight)
                latest = self.users.latest_weight(ctx.user_id)
                if latest is not None:
                    if "current_weight" in changes and weight is None:
                        raise DomainError("INVALID_INPUT", field="current_weight")
                    changes["current_weight"] = latest
            for name, value in changes.items():
                setattr(profile, name, value)
            return ProfileDTO.model_validate(profile)

    def list_weights(self, ctx: AuthContext, period: DateRangeDTO) -> list[BodyWeightDTO]:
        return [BodyWeightDTO.model_validate(row) for row in self.users.list_weights(ctx.user_id, period)]

    def _sync_measurement(self, profile: Profile, row: BodyWeightMeasurement) -> BodyWeightDTO:
        if row.measured_on > app_today():
            raise DomainError("INVALID_INPUT", field="measured_on")
        self.db.flush()
        profile.current_weight = self.users.latest_weight(profile.user_id)
        return BodyWeightDTO.model_validate(row)

    def add_weight(self, ctx: AuthContext, dto: BodyWeightInputDTO) -> BodyWeightDTO:
        with self._edit_profile(ctx.user_id) as profile:
            row = self.users.insert_weight(ctx.user_id, dto)
            return self._sync_measurement(profile, row)

    def update_weight(self, ctx: AuthContext, measurement_id: int, patch: BodyWeightPatchDTO) -> BodyWeightDTO:
        with self._edit_profile(ctx.user_id) as profile:
            row = self.users.get_weight(ctx.user_id, measurement_id)
            if row is None:
                raise DomainError("NOT_FOUND")
            for name, value in patch.model_dump(exclude_unset=True).items():
                setattr(row, name, value)
            return self._sync_measurement(profile, row)
