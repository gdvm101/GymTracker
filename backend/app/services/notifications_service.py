from app.core.config import Settings, get_settings
from app.repositories.social import SocialRepository
from app.schemas.auth import AuthContext
from app.schemas.social import NotificationDTO, NotificationKind
from app.services.award_rules import award_title


SOURCES: dict[NotificationKind, str] = {
    "achievement_awarded": "achievements",
    "friend_request": "friends",
}


def enabled_notification_kinds(settings: Settings) -> tuple[NotificationKind, ...]:
    if not settings.feature_enabled("notifications"):
        return ()
    return tuple(kind for kind, source in SOURCES.items() if settings.feature_enabled(source))


class NotificationsService:
    def __init__(self, repository: SocialRepository):
        self.repository = repository
        self.kinds = enabled_notification_kinds(get_settings())

    def record_event(self, user_id: int, kind: NotificationKind, subject_id: str) -> None:
        # The award or friend request owns this transaction.
        if kind in self.kinds:
            self.repository.insert_notification(user_id, kind, subject_id)

    def list_notifications(self, ctx: AuthContext) -> list[NotificationDTO]:
        events = self.repository.list_notifications(ctx.user_id, self.kinds)
        return [
            NotificationDTO(
                id=event.id, kind=event.kind, subject_id=event.subject_id, created_at=event.created_at,
                title=award_title(event.subject_id) if event.kind == "achievement_awarded" else "Запрос в друзья",
            )
            for event in events
        ]
