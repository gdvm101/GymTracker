import { describe, expect, it } from "vitest";
import { formatCalendarDate, isCalendarDate, todayISO } from "../app/calendar.js";
import { emptyWorkout, makeWorkoutDraft, toWorkoutPatch, toWorkoutPayload } from "./workoutDraft.js";

function exercise(repetitions, weight, exercise_id = 10) {
  return { key: 43, exercise_id, name: "Жим гантелей", sets: [{ key: 92, repetitions, weight }] };
}

function draft(...exercises) {
  return { date: "2026-10-09", comment: " Вечерняя ", exercises };
}

describe("Черновик тренировки", () => {
  it("использует локальную дату и начинает без упражнений", () => {
    expect(todayISO(new Date(2024, 1, 29, 0, 5))).toBe("2024-02-29");
    expect(emptyWorkout()).toEqual({ date: todayISO(), comment: "", exercises: [] });
    expect(formatCalendarDate("2026-10-09")).toBe("09.10.2026");
  });

  it("принимает реальные календарные даты и указывает поле ошибки", () => {
    expect(isCalendarDate("2024-02-29")).toBe(true);
    for (const date of ["2026-02-29", "2026-04-31", "0000-01-01", "09.10.2026", ""]) {
      expect(toWorkoutPayload({ ...draft(), date }).errors.date).toBeTruthy();
    }
  });

  it("UT-21 преобразует десятичную запятую, пробелы и нулевые значения в числа JSON", () => {
    const row = exercise(" 8 ", "12,50");
    row.sets.push({ key: 99, repetitions: "0", weight: "0" });
    expect(toWorkoutPayload(draft(row))).toEqual({
      errors: {}, payload: { date: "2026-10-09", comment: "Вечерняя", exercises: [{
        exercise_id: 10, position: 1,
        sets: [{ set_number: 1, repetitions: 8, weight: 12.5 }, { set_number: 2, repetitions: 0, weight: 0 }],
      }] },
    });
  });

  it("привязывает ошибку к нужному подходу и отличает пустое поле от нуля", () => {
    for (const [reps, kg, field] of [
      ["", "0", "repetitions"], ["1.5", "10", "repetitions"], ["-1", "10", "repetitions"],
      ["2147483648", "10", "repetitions"], ["2", "", "weight"], ["2", "-5", "weight"],
      ["2", "12,345", "weight"], ["2", "1e3", "weight"], ["2", "100000", "weight"],
      ["2", "12.5000000000000000000000000000000001", "weight"],
    ]) {
      const row = exercise("1", "1");
      row.sets.push({ repetitions: reps, weight: kg });
      expect(Object.keys(toWorkoutPayload(draft(row)).errors)).toEqual(["exercises.0.sets.1." + field]);
    }
    expect(toWorkoutPayload(draft(exercise("2147483647", "99999,99"))).errors).toEqual({});
  });

  it("нумерует оставшиеся строки заново и допускает повтор упражнения", () => {
    const first = exercise("3", "0");
    first.sets.unshift({ key: 1, repetitions: "12", weight: "75" });
    first.sets.shift();
    const { payload, errors } = toWorkoutPayload({ ...draft(first, exercise("4", "12,5000")), comment: " " });
    expect(errors).toEqual({});
    expect(payload.comment).toBeNull();
    expect(payload.exercises.map(row => [row.exercise_id, row.position, row.sets[0].set_number]))
      .toEqual([[10, 1, 1], [10, 2, 1]]);
  });

  it("требует упражнения и хотя бы один подход в каждом", () => {
    expect(Object.keys(toWorkoutPayload(draft()).errors)).toEqual(["exercises"]);
    expect(Object.keys(toWorkoutPayload(draft({ ...exercise("1", "1"), sets: [] })).errors)).toEqual(["exercises.0.sets"]);
  });
});

describe("Правка сохранённой тренировки", () => {
  const workout = {
    id: 8, date: "2026-10-10", comment: "Утро",
    exercises: [{ id: 1, exercise_id: 10, exercise_name: "Жим гантелей", position: 7,
      sets: [{ id: 2, set_number: 3, repetitions: 0, weight: 12.5 }] }],
  };
  const initial = makeWorkoutDraft(workout);

  it("оставляет подходы на месте при изменении даты и очистке комментария", () => {
    const changed = { ...initial, date: "2026-10-11", comment: "" };
    expect(toWorkoutPatch(changed, initial)).toEqual({ errors: {}, payload: { date: changed.date, comment: null } });
    expect(makeWorkoutDraft({ ...workout, comment: null }).comment).toBe("");
  });

  it("сравнивает числовые значения и сохраняет исходную нумерацию подходов", () => {
    const changed = makeWorkoutDraft(workout);
    const row = changed.exercises[0].sets[0];
    expect(row).toMatchObject({ weight: "12,5", repetitions: "0" });
    row.weight = "12.50";
    expect(toWorkoutPatch(changed, initial).payload).toEqual({});
    row.weight = "0";
    expect(toWorkoutPatch(changed, initial).payload).toEqual({
      exercises: [{ exercise_id: 10, position: 7, sets: [{ set_number: 3, repetitions: 0, weight: 0 }] }],
    });
    row.weight = "0,125";
    expect(toWorkoutPatch(changed, initial).errors["exercises.0.sets.0.weight"]).toBeTruthy();
  });
});

it("возвращает в редактор дробный вес, нулевые повторы и пустой комментарий", () => {
  const saved = { date: "2026-10-10", comment: null, exercises: [
    { id: 8, exercise_id: 10, exercise_name: "Жим гантелей", sets: [{ id: 7, repetitions: 0, weight: 32.25 }] },
  ] };
  const draft = makeWorkoutDraft(saved);
  expect(draft.exercises[0].sets[0].weight).toBe("32,25");
  const { errors, payload } = toWorkoutPayload(draft);
  expect(errors).toEqual({});
  expect(payload.comment).toBeNull();
  expect(payload.exercises[0].sets).toEqual([{ set_number: 1, weight: 32.25, repetitions: 0 }]);
});
