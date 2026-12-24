import { lastDays, periodError } from "../components/chartPeriod.js";

export function prepareQuestion(fields) {
  const errors = {};
  const body = { mode: fields.mode };

  if (fields.mode === "text") {
    body.text = fields.text.trim();
    if (!body.text || [...body.text].length > 1000) errors.text = "Введите вопрос от 1 до 1000 знаков.";
  } else if (fields.mode === "history") {
    if (fields.period === "custom") {
      Object.assign(errors, periodError(fields));
      if (fields.date_from) body.date_from = fields.date_from;
      if (fields.date_to) body.date_to = fields.date_to;
    } else if (fields.period !== "all") {
      Object.assign(body, lastDays(Number(fields.period)));
    }
  } else if (fields.mode === "sample") {
    body.goal = fields.goal.trim();
    body.duration_min = Number(fields.duration_min);
    const equipment = fields.equipment.trim();
    if (equipment) body.equipment = equipment;
    if (!body.goal || [...body.goal].length > 200) errors.goal = "Укажите цель от 1 до 200 знаков.";
    if (!Number.isInteger(body.duration_min) || body.duration_min < 1 || body.duration_min > 180) {
      errors.duration_min = "Укажите целое число от 1 до 180 минут.";
    }
    if ([...equipment].length > 200) errors.equipment = "Укажите оборудование в пределах 200 знаков.";
  }
  return { body, errors };
}
