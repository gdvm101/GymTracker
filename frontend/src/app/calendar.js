export function todayISO(now = new Date()) {
  const year = String(now.getFullYear()).padStart(4, "0");
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return [year, month, day].join("-");
}

export function isCalendarDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith("0000")) return false;
  const parsed = new Date(value + "T00:00:00Z");
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

export function formatCalendarDate(iso) {
  return iso.split("-").reverse().join(".");
}

export function formatAwardDate(iso, timeZone = import.meta.env.GYMTRACKER_APP_TZ) {
  return new Date(iso).toLocaleDateString("ru-RU", {
    timeZone, day: "2-digit", month: "2-digit", year: "numeric",
  });
}

export function measurementToday(now = new Date(), timeZone = import.meta.env.GYMTRACKER_APP_TZ) {
  const fields = new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" })
    .formatToParts(now);
  const part = name => fields.find(field => field.type === name).value;
  return [part("year"), part("month"), part("day")].join("-");
}
