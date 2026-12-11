from dataclasses import dataclass, field as dataclass_field
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from email_validator import EmailNotValidError, validate_email
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator


def normalize_email(value: str) -> str:
    return value.strip().lower()


class InputDTO(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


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
    def session_cookie_only(cls, value: bool) -> bool:
        if value:
            raise ValueError("Постоянный вход относится к расширению remember_me")
        return value


def json_decimal(value: object) -> Decimal:
    if type(value) not in (int, float, Decimal):
        raise ValueError("Ожидается число")
    return Decimal(str(value))


Height = Annotated[Decimal, Field(gt=0, max_digits=5, decimal_places=1), BeforeValidator(json_decimal)]
Weight = Annotated[Decimal, Field(gt=0, max_digits=6, decimal_places=2), BeforeValidator(json_decimal)]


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
