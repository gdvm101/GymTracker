from collections.abc import Iterator, Mapping
from contextlib import contextmanager

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import DomainError
from app.db.models_social import FriendLink
from app.repositories.social import SocialRepository
from app.repositories.users import UsersRepository
from app.schemas.auth import AuthContext
from app.schemas.social import (
    FriendDecisionDTO, FriendProfileDTO, FriendRequestDTO, FriendRequestInputDTO, PublicUserDTO, UserSearchMatch,
)
from app.services.notifications_service import NotificationsService


def visible_metrics(row: Mapping) -> dict:
    # An allowed but unmeasured weight is null. A private field has no key at all.
    metrics = {}
    if row.get("show_weight_to_friends"):
        metrics["current_weight"] = row["current_weight"]
    if row.get("show_stats_to_friends"):
        metrics["workout_count"] = row["workout_count"]
    return metrics


def request_dto(link: FriendLink, sender_name: str) -> FriendRequestDTO:
    return FriendRequestDTO(id=link.id, sender=PublicUserDTO(id=link.sender_id, name=sender_name),
                            recipient_id=link.recipient_id, status=link.status)


class SocialService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UsersRepository(db)
        self.social = SocialRepository(db)

    def search_users(self, ctx: AuthContext, q: str) -> list[UserSearchMatch]:
        return [UserSearchMatch.model_validate(row) for row in self.users.search_public_users(ctx.user_id, q)]

    def list_friends(self, ctx: AuthContext) -> list[PublicUserDTO]:
        return [PublicUserDTO.model_validate(row) for row in self.social.list_links(ctx.user_id)]

    def list_requests(self, ctx: AuthContext) -> list[FriendRequestDTO]:
        return [
            FriendRequestDTO(id=row["id"], sender=PublicUserDTO(id=row["sender_id"], name=row["name"]),
                             recipient_id=ctx.user_id, status="pending")
            for row in self.social.list_links(ctx.user_id, incoming=True)
        ]

    def get_friend_profile(self, ctx: AuthContext, friend_id: int) -> FriendProfileDTO:
        settings = get_settings()
        row = self.social.friend_profile(ctx.user_id, friend_id, privacy=settings.feature_enabled("privacy"),
                                         weight_history=settings.feature_enabled("weight_history"))
        if row is None:
            raise DomainError("NOT_FOUND")
        return FriendProfileDTO(id=row["id"], name=row["name"], **visible_metrics(row))

    @contextmanager
    def _edit_pair(self, user_id: int, other_id: int) -> Iterator[tuple[FriendLink | None, dict[int, str]]]:
        try:
            names = self.users.lock_public_pair(user_id, other_id)
            if len(names) != 2:
                raise DomainError("NOT_FOUND")
            yield self.social.get_pair(user_id, other_id), names
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def send_request(self, ctx: AuthContext, dto: FriendRequestInputDTO) -> FriendRequestDTO:
        if dto.recipient_id == ctx.user_id:
            raise DomainError("INVALID_INPUT", field="recipient_id")
        with self._edit_pair(ctx.user_id, dto.recipient_id) as (existing, names):
            if existing is not None:
                if existing.status != "rejected":
                    raise DomainError("CONFLICT")
                # The new request must have its own id, even for the same two accounts.
                self.db.delete(existing)
                self.db.flush()
            link = self.social.insert_request(ctx.user_id, dto.recipient_id)
            NotificationsService(self.social).record_event(link.recipient_id, "friend_request", str(link.id))
            return request_dto(link, names[ctx.user_id])

    def decide_request(self, ctx: AuthContext, request_id: int, dto: FriendDecisionDTO) -> FriendRequestDTO:
        sender_id = self.social.request_sender(request_id, ctx.user_id)
        if sender_id is None:
            raise DomainError("NOT_FOUND")
        with self._edit_pair(ctx.user_id, sender_id) as (link, names):
            # A replacement request may have been created while we waited for the locks.
            if link is None or link.id != request_id or link.recipient_id != ctx.user_id:
                raise DomainError("NOT_FOUND")
            if link.status != "pending":
                raise DomainError("CONFLICT")
            link.status = "accepted" if dto.action == "accept" else "rejected"
            return request_dto(link, names[sender_id])

    def remove_friend(self, ctx: AuthContext, friend_id: int) -> None:
        with self._edit_pair(ctx.user_id, friend_id) as (link, _):
            if link is None or link.status != "accepted":
                raise DomainError("NOT_FOUND")
            self.db.delete(link)
