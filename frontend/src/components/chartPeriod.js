import { formatCalendarDate, isCalendarDate, todayISO } from "../app/calendar.js";

export const allTime = { date_from: "", date_to: "" };

export function lastDays(days, now = new Date()) {
  const first = new Date(now);
  first.setDate(first.getDate() - days + 1);
  return { date_from: todayISO(first), date_to: todayISO(now) };
}

export function periodChoice({ date_from, date_to }, now = new Date()) {
  if (!date_from && !date_to) return "all";
  for (const days of [7, 30]) {
    const range = lastDays(days, now);
    if (date_from === range.date_from && date_to === range.date_to) return String(days);
  }
  return "custom";
}

export function periodError({ date_from: from, date_to: to }) {
  if (!from && !to) return { date_from: "Укажите хотя бы одну дату." };
  if (from && !isCalendarDate(from)) return { date_from: "Укажите корректную дату начала." };
  if (to && !isCalendarDate(to)) return { date_to: "Укажите корректную дату окончания." };
  if (from && to && from > to) return { date_to: "Дата окончания должна совпадать с датой начала или быть позже." };
  return {};
}

export function describePeriod({ date_from: from, date_to: to }) {
  if (from && to && from === to) return formatCalendarDate(from);
  if (from && to) return formatCalendarDate(from) + " — " + formatCalendarDate(to);
  if (from) return "С " + formatCalendarDate(from);
  if (to) return "По " + formatCalendarDate(to);
  return "За всё время";
}
