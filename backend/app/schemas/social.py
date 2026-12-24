from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, NonNegativeInt, PositiveInt, StringConstraints

from app.schemas.common import InputDTO, RecordId


class AccountStatusDTO(InputDTO):
    is_blocked: bool


class AchievementDTO(BaseModel):
    code: str
    title: str
    awarded_at: AwareDatetime


NotificationKind = Literal["achievement_awarded", "friend_request"]


class NotificationDTO(BaseModel):
    id: RecordId
    kind: NotificationKind
    subject_id: str
    title: str
    created_at: AwareDatetime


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


class GroupInputDTO(InputDTO):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120,
                                           pattern=r"^[^\x00]+$")]


class GroupDTO(BaseModel):
    id: RecordId
    name: str
    joined: bool


class RankingDTO(BaseModel):
    place: PositiveInt
    user: PublicUserDTO
    workout_count: NonNegativeInt
