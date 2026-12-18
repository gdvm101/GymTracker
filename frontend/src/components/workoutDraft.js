import { isCalendarDate, todayISO } from "../app/calendar.js";

export function emptyWorkout() {
  return { date: todayISO(), comment: "", exercises: [] };
}

export function draftFromWorkout(workout) {
  return {
    date: workout.date,
    comment: workout.comment ?? "",
    exercises: workout.exercises.map(entry => ({
      key: "exercise-" + entry.id,
      exercise_id: entry.exercise_id,
      name: entry.exercise_name,
      sets: entry.sets.map(row => ({
        key: "set-" + row.id,
        repetitions: String(row.repetitions),
        weight: String(row.weight),
      })),
    })),
  };
}

export function toWorkoutPayload(draft) {
  const errors = {};
  if (!isCalendarDate(draft.date)) errors.date = "Укажите календарную дату тренировки.";
  if (draft.comment.includes("\u0000")) errors.comment = "Удалите нулевой символ из комментария.";
  if (!draft.exercises.length) errors.exercises = "Добавьте хотя бы одно упражнение.";

  const exercises = draft.exercises.map((item, i) => {
    const prefix = "exercises." + i + ".sets";
    if (!item.sets.length) errors[prefix] = "Добавьте хотя бы один подход.";
    const sets = item.sets.map((row, j) => {
      const path = prefix + "." + j;
      const reps = row.repetitions.trim();
      const kg = row.weight.trim().replace(",", ".");
      const repetitions = Number(reps);
      const weight = Number(kg);
      if (!/^\d+$/.test(reps) || repetitions > 2147483647) {
        errors[path + ".repetitions"] = "Укажите целое число повторений от 0 до 2147483647.";
      }
      if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(kg) || weight >= 100000) {
        errors[path + ".weight"] = "Укажите вес от 0 до 99 999,99 кг.";
      } else if ((kg.split(".")[1] ?? "").replace(/0+$/, "").length > 2) {
        errors[path + ".weight"] = "Допускается до двух знаков после запятой.";
      }
      return { set_number: j + 1, repetitions, weight };
    });
    return { exercise_id: item.exercise_id, position: i + 1, sets };
  });
  return { errors, payload: { date: draft.date, comment: draft.comment.trim() || null, exercises } };
}
