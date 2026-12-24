from dataclasses import dataclass, field as dataclass_field
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, WithJsonSchema, field_validator, model_validator

from app.core.config import get_settings
from app.schemas.common import CalendarDate, InputDTO, json_decimal


def normalize_email(value: str) -> str:
    return value.strip().lower()


class Credentials(InputDTO):
    email: str

    @field_validator("email")
    @classmethod
    def valid_address(cls, value: str) -> str:
        address = normalize_email(value)
        try:
            # .test is used by the course fixtures. No DNS lookup is needed.
            address = validate_email(address, check_deliverability=False, test_environment=True).normalized
        except EmailNotValidError:
            raise ValueError("Некорректный e-mail") from None
        if len(address) > 254:
            raise ValueError("Слишком длинный e-mail")
        return address


class RegisterDTO(Credentials):
    password: str = Field(min_length=8, max_length=128, repr=False)


class LoginDTO(Credentials):
    password: str = Field(min_length=1, max_length=128, repr=False)
    remember_me: bool = False

    @field_validator("remember_me")
    @classmethod
    def check_remember_me(cls, value: bool) -> bool:
        if value and not get_settings().feature_enabled("remember_me"):
            raise ValueError("Постоянный вход относится к расширению remember_me")
        return value


Height = Annotated[Decimal, Field(gt=0, max_digits=5, decimal_places=1), BeforeValidator(json_decimal)]
weight_json = WithJsonSchema({"type": "number", "exclusiveMinimum": 0, "maximum": 9999.99,
                              "multipleOf": 0.01}, mode="validation")
Weight = Annotated[Decimal, Field(gt=0, max_digits=6, decimal_places=2), BeforeValidator(json_decimal), weight_json]


class BodyWeightInputDTO(InputDTO):
    measured_on: CalendarDate
    weight: Weight


class BodyWeightPatchDTO(InputDTO):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})
    measured_on: Annotated[CalendarDate | None, WithJsonSchema({"type": "string", "format": "date"}, mode="validation")] = Field(default_factory=lambda: None)
    weight: Annotated[Weight | None, weight_json] = Field(default_factory=lambda: None)

    @field_validator("*", mode="before")
    @classmethod
    def require_value(cls, value):
        if value is None:
            raise ValueError("Передайте значение или пропустите поле")
        return value

    @model_validator(mode="after")
    def contains_change(self):
        if not self.model_fields_set:
            raise ValueError("Передайте дату или массу тела")
        return self


class BodyWeightDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    measured_on: date
    weight: float


class ProfilePatchDTO(InputDTO):
    name: str = Field(default="", max_length=120)
    height: Height | None = None
    current_weight: Weight | None = None
    goal: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def contains_change(self):
        if not self.model_fields_set:
            raise ValueError("Передайте хотя бы одно поле профиля")
        return self


class ProfileDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    name: str
    height: float | None
    current_weight: float | None
    goal: str | None


class MeDTO(ProfileDTO):
    id: int
    email: str
    role: Literal["user", "admin"]


class SettingsDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    show_weight_to_friends: bool = False
    show_stats_to_friends: bool = False


class SettingsPatchDTO(InputDTO):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})
    show_weight_to_friends: bool = False
    show_stats_to_friends: bool = False

    @model_validator(mode="after")
    def contains_change(self):
        if not self.model_fields_set:
            raise ValueError("Передайте хотя бы одну настройку приватности")
        return self


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    role: Literal["user", "admin"]
    is_blocked: bool


@dataclass(frozen=True)
class AuthContext:
    user_id: int
    session_id: int
    role: str


@dataclass(frozen=True)
class LoginResult:
    user: UserPublic
    session_token: str = dataclass_field(repr=False)
    csrf_token: str = dataclass_field(repr=False)
    expires_at: datetime
    persistent: bool = False
