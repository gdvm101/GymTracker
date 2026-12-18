import { isCalendarDate, measurementToday } from "../app/calendar.js";
import { positiveMetric } from "./profileFields.js";

export function measurementDraft(row) {
  return row ? { measured_on: row.measured_on, weight: String(row.weight).replace(".", ",") }
    : { measured_on: measurementToday(), weight: "" };
}

export function measurementChanges(draft, row, today = measurementToday()) {
  const errors = {};
  const patch = {};
  if (!isCalendarDate(draft.measured_on)) errors.measured_on = "Укажите дату измерения.";
  else if (draft.measured_on > today) errors.measured_on = "Дата измерения не может быть в будущем.";
  else if (draft.measured_on !== row?.measured_on) patch.measured_on = draft.measured_on;
  const weight = positiveMetric(draft.weight, 2);
  if (!draft.weight.trim()) errors.weight = "Введите массу тела.";
  else if (weight.error) errors.weight = weight.error;
  else if (weight.value !== row?.weight) patch.weight = weight.value;
  return { patch, errors };
}
