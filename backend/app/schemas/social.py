from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, NonNegativeInt, StringConstraints

from app.schemas.common import InputDTO, RecordId


class AccountStatusDTO(InputDTO):
    is_blocked: bool


class AchievementDTO(BaseModel):
    code: str
    title: str
    awarded_at: AwareDatetime


class UserSearchQuery(InputDTO):
    q: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120,
                                         pattern=r"^[^\x00]+$")]


class PublicUserDTO(BaseModel):
    id: RecordId
    name: str


class FriendProfileDTO(PublicUserDTO):
    current_weight: float | None = None
    workout_count: NonNegativeInt = 0


class UserSearchMatch(PublicUserDTO):
    outgoing_pending: bool


class FriendRequestInputDTO(InputDTO):
    recipient_id: RecordId


class FriendDecisionDTO(InputDTO):
    action: Literal["accept", "reject"]


class FriendRequestDTO(BaseModel):
    id: RecordId
    sender: PublicUserDTO
    recipient_id: RecordId
    status: Literal["pending", "accepted", "rejected"]
