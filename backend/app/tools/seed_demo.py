"""Initial local accounts and twelve weeks of training history."""
import secrets
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import User
from app.db.models_social import FriendLink, GroupMember, Notification, TrainingGroup, UserAchievement
from app.db.session import session_factory
from app.repositories.training import TrainingRepository
from app.schemas.auth import AuthContext, BodyWeightInputDTO, ProfilePatchDTO, RegisterDTO, SettingsPatchDTO
from app.schemas.social import FriendDecisionDTO, FriendRequestInputDTO, GroupInputDTO
from app.schemas.training import ExerciseInputDTO, ProgramCreateDTO, WorkoutCreateDTO
from app.services.admin_service import AdminService
from app.services.auth_service import AuthService
from app.services.groups_service import GroupsService
from app.services.profile_service import ProfileService, app_today
from app.services.social_service import SocialService
from app.services.training_service import TrainingService
from app.tools.grant_admin import grant_admin
from app.tools.seed_exercises import seed_exercises


EXTRA = {
    "bench": ("Жим штанги лёжа", "Вес грифа и дисков вместе. В каждом подходе указывайте число полных повторений."),
    "row": ("Тяга горизонтального блока", "Тяга рукояти к поясу сидя. Вес указывается по отметке на стеке."),
    "lunge": ("Выпады с гантелями", "Укажите суммарный вес двух гантелей и общее число выпадов на обе ноги."),
    "bridge": ("Ягодичный мост со штангой", "Разгибание бёдер с опорой спиной на скамью. Записывайте вес штанги вместе с грифом."),
    "rdl": ("Румынская тяга", "Тяга со штангой на слегка согнутых ногах. Учитывайте вес грифа."),
    "press": ("Жим гантелей сидя", "Жим от плеч вверх. В поле веса укажите сумму весов обеих гантелей."),
    "legs": ("Жим ногами", "Работа в тренажёре. Укажите вес добавленных дисков без платформы."),
    "raise": ("Разведение гантелей в стороны", "Подъём рук в стороны стоя. Запишите общий вес двух гантелей."),
}

# Each exercise has a planned set and rep count, first working weight and progression step.
MAX_PLANS = [
    ("Грудь и спина", [
        ("bench", 4, 6, 55, 2.5), ("row", 3, 10, 40, 2.5),
        ("dumbbell", 3, 10, 30, 2), ("pullup", 3, 7, 0, 0),
    ]),
    ("Ноги и плечи", [
        ("squat", 4, 6, 65, 2.5), ("rdl", 3, 8, 50, 2.5),
        ("press", 3, 10, 22, 2), ("raise", 3, 12, 10, 1),
    ]),
    ("Тяга и жим", [
        ("deadlift", 3, 5, 80, 5), ("dumbbell", 4, 8, 32, 2),
        ("pulldown", 3, 10, 45, 2.5), ("pushup", 3, 14, 0, 0),
    ]),
]

LENA_PLANS = [
    ("Ноги и ягодицы", [
        ("squat", 3, 8, 30, 2.5), ("bridge", 4, 10, 40, 5),
        ("lunge", 3, 16, 10, 2), ("legs", 3, 12, 45, 5),
    ]),
    ("Верх тела", [
        ("dumbbell", 3, 10, 14, 2), ("pulldown", 3, 10, 22.5, 2.5),
        ("press", 3, 8, 10, 1), ("row", 3, 12, 20, 2.5),
    ]),
    ("Круговая тренировка", [
        ("rdl", 3, 10, 30, 2.5), ("row", 3, 12, 20, 2.5),
        ("pushup", 3, 8, 0, 0), ("bridge", 3, 12, 35, 5),
    ]),
]

MAX_NOTES = {
    0: "Первый жим после перерыва. Начал с 55 кг.",
    2: "В становой оставил запас на пару повторений.",
    4: "Приседал с паузой в нижней точке.",
    8: "Хват устал раньше спины. Между подходами добавил минуту отдыха.",
    10: "Снимал присед сбоку, проверял глубину.",
    12: "Жим пошёл легче с более узким хватом.",
    15: "Облегчённая неделя. Сократил каждый блок на один подход.",
    19: "Вернулся к обычному объёму. Плечи в порядке.",
    23: "Закончил тренировку отжиманиями в спокойном темпе.",
    26: "В последнем подходе тяги сделал паузу перед пятым повторением.",
    30: "В зале было много людей, между упражнениями получились длинные перерывы.",
    33: "На жиме впервые дошёл до 70 кг.",
    34: "Присед сегодня уверенный, вес пока оставлю.",
    35: "Последний подход жима гантелей дался тяжело.",
}
LENA_NOTES = {
    0: "Записала начальные веса на ноги.",
    1: "Для жима взяла две гантели по 7 кг.",
    3: "В выпадах больше следила за равновесием.",
    6: "Попробовала узкую рукоять на верхнем блоке.",
    8: "Короткая тренировка перед парами.",
    12: "Уменьшила нагрузку на этой неделе.",
    16: "Мост с паузой в верхней точке.",
    20: "Хорошо чувствую спину на горизонтальной тяге.",
    22: "После разминки присед пошёл заметно легче.",
    27: "Все подходы без спешки, отдых около двух минут.",
    28: "Закончила на десять минут раньше обычного.",
}


def account(db, email, name, password, *, admin=False, **profile):
    user = AuthService(db).register(RegisterDTO(email=email, password=password))
    if admin:
        grant_admin(db, email)
        db.commit()
    ctx = AuthContext(user.id, 0, "admin" if admin else "user")
    ProfileService(db).update_profile(ctx, ProfilePatchDTO(name=name, **profile))
    return ctx


def exercise_ids(db, admin):
    ids = dict(dumbbell=10, pulldown=11, squat=12, deadlift=13, pullup=14, pushup=15)
    service = AdminService(db)
    for code, (name, description) in EXTRA.items():
        exercise = service.create_exercise(admin, ExerciseInputDTO(name=name, description=description))
        ids[code] = exercise.id
    return ids


def performed_sets(entry, week, index, position):
    code, count, reps, first, step = entry
    level = (0, 0, 1, 1, 2, 0, 2, 3, 3, 4, 5, 6)[week]
    if week == 5:
        count -= 1
    if step == 0:
        reps += level // 2
    working = first + step * level
    result = []
    for number in range(1, count + 1):
        weight = working
        if number == 1 and count >= 3 and step and code != "raise":
            weight = max(step, working - 2 * step)
        actual = reps
        if number == count and (index + position) % 3 == 0:
            actual -= 2 if code == "lunge" else 1
        elif number == 1 and index % 2:
            actual += 2 if code == "lunge" else 1
        result.append(dict(set_number=number, repetitions=actual, weight=weight))
    return result


def event_time(day, hour):
    return datetime.combine(day, time(hour, 30), ZoneInfo(get_settings().app_tz))


def fill_history(db, ctx, plans, ids, today, weights, notes, *, three_days, share_weight):
    profile = ProfileService(db)
    profile.update_settings(ctx, SettingsPatchDTO(show_stats_to_friends=True, show_weight_to_friends=share_weight))
    for offset, weight in zip([83, 77, 70, 63, 56, 49, 42, 35, 28, 21, 14, 9, 5, 1], weights, strict=True):
        profile.add_weight(ctx, BodyWeightInputDTO(measured_on=today - timedelta(days=offset), weight=weight))

    training = TrainingService(TrainingRepository(db))
    for title, entries in plans:
        items = [dict(exercise_id=ids[code], planned_sets=sets, planned_reps=reps, position=position)
                 for position, (code, sets, reps, _, _) in enumerate(entries, 1)]
        training.create_program(ctx, ProgramCreateDTO(name=title, exercises=items))

    index = 0
    for week in range(12):
        if three_days:
            schedule = [(5, 0), (3, 1), (0, 2)]
        elif week in (1, 3, 6, 8, 10):
            schedule = [(6, 0), (4, 1), (1, 2)]
        else:
            schedule = [(4, 0), (1, 1)]
        for offset, plan_id in schedule:
            day = today - timedelta(days=7 * (11 - week) + offset)
            entries = plans[plan_id][1]
            exercises = [
                dict(exercise_id=ids[entry[0]], position=pos, sets=performed_sets(entry, week, index, pos))
                for pos, entry in enumerate(entries, 1)
            ]
            draft = WorkoutCreateDTO(date=day, comment=notes.get(index), exercises=exercises)
            saved = training.save_workout(ctx, draft, achievements=True, records=True)
            for award in saved.new_achievements:
                timestamp = event_time(day, 19 if three_days else 17)
                db.execute(update(UserAchievement).where(
                    UserAchievement.user_id == ctx.user_id, UserAchievement.code == award.code
                ).values(awarded_at=timestamp))
                db.execute(update(Notification).where(
                    Notification.user_id == ctx.user_id, Notification.kind == "achievement_awarded",
                    Notification.subject_id == award.code
                ).values(created_at=timestamp))
            index += 1
    db.commit()


def link_profiles(db, first, second, today):
    social = SocialService(db)
    invitation = social.send_request(first, FriendRequestInputDTO(recipient_id=second.user_id))
    social.decide_request(second, invitation.id, FriendDecisionDTO(action="accept"))
    invited = event_time(today - timedelta(days=78), 12)
    db.execute(update(FriendLink).where(FriendLink.id == invitation.id).values(created_at=invited))
    db.execute(update(Notification).where(
        Notification.user_id == second.user_id, Notification.kind == "friend_request",
        Notification.subject_id == str(invitation.id)
    ).values(created_at=invited))
    groups = GroupsService(db)
    group = groups.create_group(first, GroupInputDTO(name="Силовые тренировки"))
    groups.join_group(second, group.id)
    joined = event_time(today - timedelta(days=77), 15)
    db.execute(update(TrainingGroup).where(TrainingGroup.id == group.id).values(created_at=joined))
    db.execute(update(GroupMember).where(GroupMember.group_id == group.id).values(joined_at=joined))
    db.commit()


def initialize_profiles(engine) -> dict[str, str]:
    # Service commits release savepoints. Only the outer transaction publishes the full dataset.
    with engine.begin() as connection:
        connection.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
        if connection.scalar(select(User.id).limit(1)) is not None:
            return {}
        passwords = {email: secrets.token_urlsafe(15) for email in (
            "max@example.org", "lena@example.org", "admin@example.org",
        )}
        with Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as db:
            seed_exercises(db)
            today = app_today()
            first = account(db, "max@example.org", "Максим Волков", passwords["max@example.org"],
                            height=182, goal="Увеличить рабочий вес в жиме и приседаниях")
            second = account(db, "lena@example.org", "Елена Орлова", passwords["lena@example.org"],
                             height=167, goal="Укрепить спину и улучшить выносливость")
            admin = account(db, "admin@example.org", "Администратор", passwords["admin@example.org"], admin=True)
            ids = exercise_ids(db, admin)
            fill_history(db, first, MAX_PLANS, ids, today,
                         [76.2, 76.5, 76.4, 76.8, 76.9, 77.3, 77.1, 77.6, 77.8, 78.1, 78.0, 78.4, 78.6, 78.5],
                         MAX_NOTES, three_days=True, share_weight=True)
            fill_history(db, second, LENA_PLANS, ids, today,
                         [62.8, 62.6, 62.9, 62.4, 62.3, 62.5, 62.1, 62.0, 61.8, 62.1, 61.9, 61.6, 61.7, 61.5],
                         LENA_NOTES, three_days=False, share_weight=False)
            link_profiles(db, first, second, today)
    return passwords


def main():
    with session_factory()() as db:
        passwords = initialize_profiles(db.get_bind())
    if not passwords:
        print("В базе уже есть пользователи. Для примеров нужна отдельная пустая база.")
        return
    print("Созданы три профиля. Пароли выводятся один раз.")
    for email, password in passwords.items():
        print(f"{email}  {password}")


if __name__ == "__main__":
    main()
