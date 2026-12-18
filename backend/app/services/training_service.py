import hashlib
import json

from app.core.errors import DomainError
from app.repositories.social import SocialRepository
from app.repositories.training import TrainingRepository
from app.repositories.users import UsersRepository
from app.schemas.auth import AuthContext
from app.schemas.training import (
    ExerciseDTO, ExerciseListDTO, ProgramCreateDTO, ProgramDTO, ProgramExerciseDTO, ProgramExerciseInput,
    ProgramExercisePatchDTO, ProgramListItemDTO, ProgramPatchDTO, WorkoutCreateDTO, WorkoutDTO,
    WorkoutEntries, WorkoutExerciseDTO, WorkoutFiltersDTO, WorkoutListDTO, WorkoutPatchDTO, WorkoutSetDTO, workout_result_model,
)
from app.services.achievements_service import AchievementsService
from app.services.statistics_service import StatisticsService


def program_revision(program_id: int, name: str, entries: list[ProgramExerciseDTO]) -> str:
    rows = [[item.id, item.exercise_id, item.planned_sets, item.planned_reps, item.position]
            for item in sorted(entries, key=lambda item: item.position)]
    payload = json.dumps([program_id, name, rows], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def program_snapshot(rows) -> ProgramDTO:
    if not rows:
        raise DomainError("NOT_FOUND")
    program = rows[0][0]
    entries = [ProgramExerciseDTO(id=entry.id, exercise_id=entry.exercise_id, name=label,
                                  planned_sets=entry.planned_sets, planned_reps=entry.planned_reps,
                                  position=entry.position)
               for _, entry, label in rows if entry is not None]
    return ProgramDTO(id=program.id, name=program.name, exercises=entries,
                      revision=program_revision(program.id, program.name, entries))


class TrainingService:
    def __init__(self, repository: TrainingRepository):
        self.repository = repository

    def list_exercises(self, ctx: AuthContext, search: str | None = None) -> ExerciseListDTO:
        return ExerciseListDTO(items=self.repository.find_exercises(search))

    def get_exercise(self, ctx: AuthContext, id: int) -> ExerciseDTO:
        exercise = self.repository.get_exercise(id)
        if exercise is None:
            raise DomainError("NOT_FOUND")
        return ExerciseDTO.model_validate(exercise)

    def list_programs(self, ctx: AuthContext) -> list[ProgramListItemDTO]:
        return [ProgramListItemDTO.model_validate(row) for row in self.repository.list_programs(ctx.user_id)]

    def get_program(self, ctx: AuthContext, program_id: int) -> ProgramDTO:
        return program_snapshot(self.repository.get_program(ctx.user_id, program_id))

    def _saved_program(self, ctx: AuthContext, program_id: int) -> ProgramDTO:
        self.repository.flush()
        return self.get_program(ctx, program_id)

    def _lock_program(self, ctx: AuthContext, program_id: int):
        program = self.repository.lock_program(ctx.user_id, program_id)
        if program is None:
            raise DomainError("NOT_FOUND")
        return program

    def delete_program(self, ctx: AuthContext, program_id: int) -> None:
        with self.repository.transaction():
            program = self._lock_program(ctx, program_id)
            self.repository.delete_program(program)

    def _get_entry(self, program_id: int, entry_id: int):
        entry = self.repository.get_program_exercise(program_id, entry_id)
        if entry is None:
            raise DomainError("NOT_FOUND")
        return entry

    def _check_entries(self, items: list[ProgramExerciseInput]):
        known = self.repository.existing_exercises({item.exercise_id for item in items})
        positions = set()
        for index, item in enumerate(items):
            if item.position in positions:
                raise DomainError("INVALID_INPUT", field=f"exercises.{index}.position")
            if item.exercise_id not in known:
                raise DomainError("NOT_FOUND", field=f"exercises.{index}.exercise_id")
            positions.add(item.position)

    def create_program(self, ctx: AuthContext, dto: ProgramCreateDTO) -> ProgramDTO:
        with self.repository.transaction():
            self._check_entries(dto.exercises)
            program = self.repository.insert_program(ctx.user_id, dto.name)
            for item in dto.exercises:
                self.repository.add_program_exercise(program.id, item.model_dump())
            return self._saved_program(ctx, program.id)

    def update_program(self, ctx: AuthContext, program_id: int, patch: ProgramPatchDTO) -> ProgramDTO:
        with self.repository.transaction():
            program = self._lock_program(ctx, program_id)
            # Fetch the snapshot in a separate statement after obtaining the parent lock.
            rows = self.repository.get_program(ctx.user_id, program_id)
            if patch.expected_revision is not None and program_snapshot(rows).revision != patch.expected_revision:
                raise DomainError("CONFLICT")
            if patch.exercises is not None:
                self._replace_entries(program_id, rows, patch.exercises)
            if patch.name is not None:
                program.name = patch.name
            return self._saved_program(ctx, program_id)

    def _replace_entries(self, program_id, rows, items):
        self._check_entries(items)
        existing = {entry.id: entry for _, entry, _ in rows if entry is not None}
        retained = set()
        for index, item in enumerate(items):
            if item.id is None:
                continue
            if item.id not in existing:
                raise DomainError("NOT_FOUND", field=f"exercises.{index}.id")
            if item.id in retained:
                raise DomainError("INVALID_INPUT", field=f"exercises.{index}.id")
            retained.add(item.id)

        self.repository.defer_program_positions()
        for entry_id in existing.keys() - retained:
            self.repository.remove_program_exercise(existing[entry_id])
        for item in items:
            values = item.model_dump(exclude={"id"})
            if item.id is None:
                self.repository.add_program_exercise(program_id, values)
            else:
                self.repository.update_program_exercise(existing[item.id], values)

    def add_program_exercise(self, ctx: AuthContext, program_id: int, item: ProgramExerciseInput) -> ProgramDTO:
        with self.repository.transaction():
            self._lock_program(ctx, program_id)
            if not self.repository.existing_exercises({item.exercise_id}):
                raise DomainError("NOT_FOUND", field="exercise_id")
            if self.repository.position_is_taken(program_id, item.position):
                raise DomainError("CONFLICT", field="position")
            self.repository.add_program_exercise(program_id, item.model_dump())
            return self._saved_program(ctx, program_id)

    def update_program_exercise(self, ctx: AuthContext, program_id: int, entry_id: int,
                                patch: ProgramExercisePatchDTO) -> ProgramDTO:
        with self.repository.transaction():
            self._lock_program(ctx, program_id)
            entry = self._get_entry(program_id, entry_id)
            if patch.position is not None and self.repository.position_is_taken(program_id, patch.position, entry_id):
                raise DomainError("CONFLICT", field="position")
            self.repository.update_program_exercise(entry, patch.model_dump(exclude_unset=True))
            return self._saved_program(ctx, program_id)

    def remove_program_exercise(self, ctx: AuthContext, program_id: int, entry_id: int) -> ProgramDTO:
        with self.repository.transaction():
            self._lock_program(ctx, program_id)
            self.repository.remove_program_exercise(self._get_entry(program_id, entry_id))
            return self._saved_program(ctx, program_id)

    def list_workouts(self, ctx: AuthContext, filters: WorkoutFiltersDTO) -> WorkoutListDTO:
        if filters.exercise_id is not None and not self.repository.get_exercise(filters.exercise_id):
            raise DomainError("NOT_FOUND", field="exercise_id")
        return WorkoutListDTO(items=self.repository.list_workouts(ctx.user_id, filters))

    def _check_workout_exercises(self, exercises: WorkoutEntries):
        available = self.repository.existing_exercises({item.exercise_id for item in exercises})
        for index, item in enumerate(exercises):
            if item.exercise_id not in available:
                raise DomainError("NOT_FOUND", field=f"exercises.{index}.exercise_id")

    def _lock_owner(self, ctx: AuthContext):
        owner = UsersRepository(self.repository.db).lock_user(ctx.user_id)
        if owner is None:
            raise DomainError("UNAUTHENTICATED")
        if owner.is_blocked:
            raise DomainError("ACCOUNT_BLOCKED")

    def _lock_workout(self, ctx: AuthContext, workout_id: int):
        self._lock_owner(ctx)
        workout = self.repository.lock_workout(ctx.user_id, workout_id)
        if workout is None:
            raise DomainError("NOT_FOUND")
        return workout

    def update_workout(self, ctx: AuthContext, workout_id: int, patch: WorkoutPatchDTO) -> WorkoutDTO:
        with self.repository.transaction():
            workout = self._lock_workout(ctx, workout_id)
            if patch.date is not None:
                workout.date = patch.date
            if "comment" in patch.model_fields_set:
                workout.comment = patch.comment
            if patch.exercises is not None:
                self._check_workout_exercises(patch.exercises)
                self.repository.replace_workout_exercises(workout_id, patch.exercises)
            self.repository.flush()
            return self.get_workout(ctx, workout_id)

    def delete_workout(self, ctx: AuthContext, workout_id: int) -> None:
        with self.repository.transaction():
            self.repository.delete_workout(self._lock_workout(ctx, workout_id))

    def save_workout(self, ctx: AuthContext, dto: WorkoutCreateDTO, *, records: bool = False,
                     achievements: bool = False) -> WorkoutDTO:
        with self.repository.transaction():
            self._check_workout_exercises(dto.exercises)
            if records or achievements:
                self._lock_owner(ctx)
            extra = {}
            if records:
                extra["new_records"] = StatisticsService(self.repository).find_new_records(ctx, dto)
            workout_id = self.repository.insert_workout(ctx.user_id, dto)
            if achievements:
                count = self.repository.count_workouts(ctx.user_id, None, None)
                awards = AchievementsService(SocialRepository(self.repository.db))
                extra["new_achievements"] = awards.award_for_workout(ctx.user_id, count)
            model = workout_result_model(records=records, achievements=achievements)
            return self._read_workout(ctx.user_id, workout_id, model, **extra)

    def get_workout(self, ctx: AuthContext, workout_id: int) -> WorkoutDTO:
        return self._read_workout(ctx.user_id, workout_id, WorkoutDTO)

    def _read_workout(self, user_id: int, workout_id: int, model: type[WorkoutDTO], **extra) -> WorkoutDTO:
        rows = self.repository.get_workout(user_id, workout_id)
        if not rows:
            raise DomainError("NOT_FOUND")
        workout = rows[0][0]
        result = model(id=workout.id, date=workout.date, comment=workout.comment, exercises=[], **extra)
        for _, entry, name, work_set in rows:
            if entry is None:
                continue
            if not result.exercises or result.exercises[-1].id != entry.id:
                result.exercises.append(WorkoutExerciseDTO(id=entry.id, exercise_id=entry.exercise_id,
                                                          exercise_name=name, position=entry.position, sets=[]))
            if work_set is not None:
                result.exercises[-1].sets.append(WorkoutSetDTO.model_validate(work_set))
        return result
