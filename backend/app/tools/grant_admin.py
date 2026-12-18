from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.db.session import session_factory
from app.repositories.users import UsersRepository
from app.schemas.auth import Credentials


def grant_admin(db: Session, email: str) -> bool:
    users = UsersRepository(db)
    target = users.find_user_by_email(Credentials(email=email).email, lock=True)
    if target is None:
        raise DomainError("NOT_FOUND")
    if target.is_blocked:
        raise DomainError("ACCOUNT_BLOCKED")
    if target.role == "admin":
        return False
    target.role = "admin"
    users.revoke_user_sessions(target.id)
    return True


def main() -> None:
    email = input("Электронная почта зарегистрированного аккаунта: ")
    try:
        with session_factory().begin() as db:
            changed = grant_admin(db, email)
    except ValidationError:
        raise SystemExit("Проверьте электронную почту.") from None
    except DomainError as exc:
        messages = {
            "NOT_FOUND": "Сначала зарегистрируйте этот аккаунт.",
            "ACCOUNT_BLOCKED": "Аккаунт заблокирован.",
            "CONFLICT": "Аккаунт занят. Повторите команду после завершения операции.",
        }
        raise SystemExit(messages[exc.code]) from None
    if changed:
        print("Роль администратора назначена. Войдите в аккаунт заново.")
    else:
        print("У аккаунта уже есть роль администратора.")


if __name__ == "__main__":
    main()
