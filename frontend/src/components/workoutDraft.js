import { isCalendarDate, todayISO } from "../app/calendar.js";

export function emptyWorkout() {
  return { date: todayISO(), comment: "", exercises: [] };
}

export function makeWorkoutDraft(workout) {
  return {
    date: workout.date,
    comment: workout.comment ?? "",
    exercises: workout.exercises.map(entry => ({
      key: "saved-" + entry.id,
      exercise_id: entry.exercise_id,
      name: entry.exercise_name,
      position: entry.position,
      sets: entry.sets.map(row => ({
        key: "saved-" + row.id,
        set_number: row.set_number,
        repetitions: String(row.repetitions),
        weight: String(row.weight).replace(".", ","),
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
      return { set_number: row.set_number ?? j + 1, repetitions, weight };
    });
    return { exercise_id: item.exercise_id, position: item.position ?? i + 1, sets };
  });
  return { errors, payload: { date: draft.date, comment: draft.comment.trim() || null, exercises } };
}

export function toWorkoutPatch(draft, initial) {
  const { errors, payload } = toWorkoutPayload(draft);
  const original = toWorkoutPayload(initial).payload;
  if (payload.date === original.date) delete payload.date;
  if (payload.comment === original.comment) delete payload.comment;
  if (JSON.stringify(payload.exercises) === JSON.stringify(original.exercises)) delete payload.exercises;
  return { errors, payload };
}
