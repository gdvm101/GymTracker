AWARD_RULES = {
    "workout_1": (1, "Первая тренировка"),
    "workout_10": (10, "10 тренировок"),
    "workout_100": (100, "100 тренировок"),
}


def award_title(code: str) -> str:
    return AWARD_RULES[code][1] if code in AWARD_RULES else "Достижение"
