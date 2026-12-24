from datetime import date
from decimal import Decimal
from itertools import groupby

from sqlalchemy import delete, distinct, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import Exercise, Program, ProgramExercise, Workout, WorkoutExercise, WorkoutSet
from app.db.session import transaction
from app.schemas.training import ExerciseInputDTO, WorkoutCreateDTO, WorkoutExerciseInput, WorkoutFiltersDTO


class TrainingRepository:
    def __init__(self, db: Session):
        self.db = db

    def insert_missing_exercises(self, rows: list[dict]) -> list[int]:
        # The unique index arbitrates two concurrent seed runs.
        statement = (insert(Exercise).values(rows)
                     .on_conflict_do_nothing(index_elements=[Exercise.id])
                     .returning(Exercise.id))
        return list(self.db.scalars(statement))

    def find_exercises(self, search: str | None = None):
        statement = select(Exercise)
        if search:
            statement = statement.where(Exercise.name.icontains(search, autoescape=True))
        return self.db.scalars(statement.order_by(Exercise.name, Exercise.id)).all()

    def get_exercise(self, exercise_id: int) -> Exercise | None:
        return self.db.get(Exercise, exercise_id)

    def insert_exercise(self, dto: ExerciseInputDTO) -> Exercise:
        exercise = Exercise(**dto.model_dump())
        self.db.add(exercise)
        self.db.flush()
        return exercise

    def lock_exercise(self, exercise_id: int) -> Exercise | None:
        statement = (select(Exercise).where(Exercise.id == exercise_id)
                     .with_for_update().execution_options(populate_existing=True))
        return self.db.scalar(statement)

    def existing_exercises(self, ids: set[int]) -> set[int]:
        if not ids:
            return set()
        return set(self.db.scalars(select(Exercise.id).where(Exercise.id.in_(ids))))

    def list_programs(self, user_id: int):
        statement = (select(Program.id, Program.name, func.count(ProgramExercise.id).label("exercise_count"))
                     .outerjoin(ProgramExercise).where(Program.user_id == user_id)
                     .group_by(Program.id).order_by(Program.id.desc()))
        return self.db.execute(statement).mappings().all()

    def get_program(self, user_id: int, program_id: int):
        statement = (select(Program, ProgramExercise, Exercise.name).select_from(Program)
                     .outerjoin(ProgramExercise, ProgramExercise.program_id == Program.id)
                     .outerjoin(Exercise, Exercise.id == ProgramExercise.exercise_id)
                     .where(Program.user_id == user_id, Program.id == program_id)
                     .order_by(ProgramExercise.position))
        return self.db.execute(statement).all()

    def flush(self):
        self.db.flush()

    def lock_program(self, user_id: int, program_id: int):
        return self.db.scalar(select(Program).where(Program.id == program_id, Program.user_id == user_id)
                              .with_for_update())

    def transaction(self):
        return transaction(self.db)

    def insert_program(self, user_id: int, name: str) -> Program:
        program = Program(user_id=user_id, name=name)
        self.db.add(program)
        self.db.flush()
        return program

    def delete_program(self, program: Program) -> None:
        # PostgreSQL cascades this deletion only to the plan's program_exercises.
        self.db.delete(program)

    def defer_program_positions(self):
        self.db.execute(text("SET CONSTRAINTS uq_program_position DEFERRED"))

    def add_program_exercise(self, program_id: int, values: dict):
        self.db.add(ProgramExercise(program_id=program_id, **values))

    def get_program_exercise(self, program_id: int, entry_id: int):
        return self.db.scalar(select(ProgramExercise).where(
            ProgramExercise.program_id == program_id, ProgramExercise.id == entry_id))

    def position_is_taken(self, program_id: int, position: int, except_entry: int | None = None) -> bool:
        statement = select(ProgramExercise.id).where(ProgramExercise.program_id == program_id,
                                                     ProgramExercise.position == position)
        if except_entry is not None:
            statement = statement.where(ProgramExercise.id != except_entry)
        return self.db.scalar(statement) is not None

    def update_program_exercise(self, entry: ProgramExercise, values: dict):
        for field, value in values.items():
            setattr(entry, field, value)

    def remove_program_exercise(self, entry: ProgramExercise):
        self.db.delete(entry)

    def insert_workout(self, user_id: int, dto: WorkoutCreateDTO) -> int:
        workout = Workout(user_id=user_id, date=dto.date, comment=dto.comment)
        self.db.add(workout)
        self.db.flush()
        self._insert_workout_exercises(workout.id, dto.exercises)
        return workout.id

    def lock_workout(self, user_id: int, workout_id: int) -> Workout | None:
        statement = (select(Workout).where(Workout.id == workout_id, Workout.user_id == user_id)
                     .with_for_update().execution_options(populate_existing=True))
        return self.db.scalar(statement)

    def delete_workout(self, workout: Workout) -> None:
        # PostgreSQL cascades the delete to this workout's exercises and sets.
        self.db.delete(workout)

    def replace_workout_exercises(self, workout_id: int, exercises: list[WorkoutExerciseInput]):
        self.db.execute(delete(WorkoutExercise).where(WorkoutExercise.workout_id == workout_id))
        self._insert_workout_exercises(workout_id, exercises)

    def _insert_workout_exercises(self, workout_id: int, exercises: list[WorkoutExerciseInput]):
        ordered = sorted(exercises, key=lambda item: item.position)
        entries = [WorkoutExercise(workout_id=workout_id, exercise_id=item.exercise_id, position=item.position)
                   for item in ordered]
        self.db.add_all(entries)
        self.db.flush()
        for entry, item in zip(entries, ordered, strict=True):
            self.db.add_all(WorkoutSet(workout_exercise_id=entry.id, **work_set.model_dump())
                            for work_set in sorted(item.sets, key=lambda row: row.set_number))
        self.db.flush()

    def list_workouts(self, user_id: int, filters: WorkoutFiltersDTO | None = None):
        filters = filters or WorkoutFiltersDTO()
        statement = (select(Workout.id, Workout.date, Workout.comment,
                            func.count(distinct(WorkoutExercise.id)).label("exercise_count"),
                            func.count(WorkoutSet.id).label("set_count"))
                     .select_from(Workout).outerjoin(WorkoutExercise).outerjoin(WorkoutSet)
                     .group_by(Workout.id).order_by(Workout.date.desc(), Workout.id.desc()))
        statement = self._workouts_in_period(statement, user_id, filters.date_from, filters.date_to)
        if filters.exercise_id is not None:
            # Match the workout without narrowing the rows used to count exercises and sets.
            includes_exercise = (select(WorkoutExercise.id)
                                 .where(WorkoutExercise.workout_id == Workout.id,
                                        WorkoutExercise.exercise_id == filters.exercise_id)
                                 .correlate(Workout).exists())
            statement = statement.where(includes_exercise)
        return self.db.execute(statement).mappings().all()

    def history_context(self, user_id: int, date_from: date | None, date_to: date | None) -> list[dict]:
        # Limit sessions before joining the sets, so the oldest session is still complete.
        period = self._workouts_in_period(select(Workout.id, Workout.date), user_id, date_from, date_to)
        recent = period.order_by(Workout.date.desc(), Workout.id.desc()).limit(20).subquery()
        statement = (select(recent.c.id, recent.c.date, WorkoutExercise.position, Exercise.name,
                            WorkoutSet.set_number, WorkoutSet.repetitions, WorkoutSet.weight)
                     .select_from(recent)
                     .join(WorkoutExercise, WorkoutExercise.workout_id == recent.c.id)
                     .join(Exercise, Exercise.id == WorkoutExercise.exercise_id)
                     .join(WorkoutSet, WorkoutSet.workout_exercise_id == WorkoutExercise.id)
                     .order_by(recent.c.date.desc(), recent.c.id.desc(), WorkoutExercise.position,
                               WorkoutSet.set_number))
        workouts = []
        for (_, day), rows in groupby(self.db.execute(statement), lambda row: (row.id, row.date)):
            exercises = []
            for (_, name), sets in groupby(rows, lambda row: (row.position, row.name)):
                exercises.append({"name": name, "sets": [
                    {"set_number": row.set_number, "repetitions": row.repetitions, "weight_kg": float(row.weight)}
                    for row in sets
                ]})
            workouts.append({"date": day.isoformat(), "exercises": exercises})
        return workouts

    def get_workout(self, user_id: int, workout_id: int):
        statement = (select(Workout, WorkoutExercise, Exercise.name, WorkoutSet).select_from(Workout)
                     .outerjoin(WorkoutExercise, WorkoutExercise.workout_id == Workout.id)
                     .outerjoin(Exercise, Exercise.id == WorkoutExercise.exercise_id)
                     .outerjoin(WorkoutSet, WorkoutSet.workout_exercise_id == WorkoutExercise.id)
                     .where(Workout.user_id == user_id, Workout.id == workout_id)
                     .order_by(WorkoutExercise.position, WorkoutSet.set_number))
        return self.db.execute(statement).all()

    @staticmethod
    def _workouts_in_period(statement, user_id: int, date_from: date | None, date_to: date | None):
        statement = statement.where(Workout.user_id == user_id)
        if date_from is not None:
            statement = statement.where(Workout.date >= date_from)
        if date_to is not None:
            statement = statement.where(Workout.date <= date_to)
        return statement

    @classmethod
    def workout_count_query(cls, user_id: int, date_from: date | None = None, date_to: date | None = None):
        return cls._workouts_in_period(select(func.count()).select_from(Workout), user_id, date_from, date_to)

    def count_workouts(self, user_id: int, date_from: date | None, date_to: date | None) -> int:
        return self.db.scalar(self.workout_count_query(user_id, date_from, date_to))

    def progress_rows(self, user_id: int, exercise_id: int, date_from: date | None, date_to: date | None):
        statement = (select(Workout.id.label("workout_id"), Workout.date, func.max(WorkoutSet.weight).label("value"))
                     .select_from(Workout)
                     .join(WorkoutExercise, WorkoutExercise.workout_id == Workout.id)
                     .join(WorkoutSet, WorkoutSet.workout_exercise_id == WorkoutExercise.id)
                     .where(WorkoutExercise.exercise_id == exercise_id, WorkoutSet.repetitions > 0)
                     .group_by(Workout.date, Workout.id).order_by(Workout.date, Workout.id))
        return self.db.execute(self._workouts_in_period(statement, user_id, date_from, date_to)).mappings().all()

    def sum_volume(self, user_id: int, date_from: date | None, date_to: date | None) -> Decimal:
        total = func.sum(WorkoutSet.weight * WorkoutSet.repetitions)
        statement = (select(func.coalesce(total, 0)).select_from(Workout)
                     .join(WorkoutExercise, WorkoutExercise.workout_id == Workout.id)
                     .join(WorkoutSet, WorkoutSet.workout_exercise_id == WorkoutExercise.id)
                     .join(Exercise, Exercise.id == WorkoutExercise.exercise_id)
                     .where(Exercise.load_type == "external"))
        return self.db.scalar(self._workouts_in_period(statement, user_id, date_from, date_to))

    def record_maxima(self, user_id: int, exercise_ids: set[int] | None = None):
        statement = (select(Exercise.id.label("exercise_id"), Exercise.name.label("exercise_name"),
                            func.max(WorkoutSet.weight).label("max_weight"))
                     .select_from(Workout).join(WorkoutExercise).join(WorkoutSet)
                     .join(Exercise, Exercise.id == WorkoutExercise.exercise_id)
                     .where(Workout.user_id == user_id, Exercise.load_type == "external", WorkoutSet.repetitions > 0)
                     .group_by(Exercise.id, Exercise.name).order_by(Exercise.name, Exercise.id))
        if exercise_ids is not None:
            statement = statement.where(Exercise.id.in_(exercise_ids))
        return self.db.execute(statement).mappings().all()
