from datetime import date

from sqlalchemy import distinct, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import Exercise, Program, ProgramExercise, Workout, WorkoutExercise, WorkoutSet


class TrainingRepository:
    def __init__(self, db: Session):
        self.db = db

    def insert_missing_exercises(self, rows: list[dict]) -> list[int]:
        # The unique index arbitrates two concurrent seed runs.
        statement = (insert(Exercise).values(rows)
                     .on_conflict_do_nothing(index_elements=[Exercise.id])
                     .returning(Exercise.id))
        return list(self.db.scalars(statement))

    def list_programs(self, user_id: int):
        statement = (select(Program.id, Program.name, func.count(ProgramExercise.id).label("exercise_count"))
                     .outerjoin(ProgramExercise).where(Program.user_id == user_id)
                     .group_by(Program.id).order_by(Program.id.desc()))
        return self.db.execute(statement).mappings().all()

    def list_workouts(self, user_id: int):
        statement = (select(Workout.id, Workout.date, Workout.comment,
                            func.count(distinct(WorkoutExercise.id)).label("exercise_count"),
                            func.count(WorkoutSet.id).label("set_count"))
                     .select_from(Workout).outerjoin(WorkoutExercise).outerjoin(WorkoutSet)
                     .where(Workout.user_id == user_id).group_by(Workout.id)
                     .order_by(Workout.date.desc(), Workout.id.desc()))
        return self.db.execute(statement).mappings().all()

    def count_workouts(self, user_id: int, date_from: date | None, date_to: date | None) -> int:
        statement = select(func.count()).select_from(Workout).where(Workout.user_id == user_id)
        if date_from is not None:
            statement = statement.where(Workout.date >= date_from)
        if date_to is not None:
            statement = statement.where(Workout.date <= date_to)
        return self.db.scalar(statement)
