import { ApiError, request } from "./httpClient.js";

export function periodQuery({ date_from, date_to } = {}) {
  const query = new URLSearchParams();
  if (date_from) query.set("date_from", date_from);
  if (date_to) query.set("date_to", date_to);
  return query.size ? "?" + query.toString() : "";
}

export async function getSummary(signal, period) {
  const summary = await request("GET", "/stats/summary" + periodQuery(period), { signal });
  if (!Number.isSafeInteger(summary?.workout_count) || summary.workout_count < 0) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать число тренировок.");
  }
  return summary;
}

export function isRecordList(items) {
  return Array.isArray(items) && items.every(row =>
    Number.isSafeInteger(row?.exercise_id) && row.exercise_id > 0 && typeof row.exercise_name === "string" &&
    Number.isFinite(row.max_weight) && row.max_weight >= 0);
}

export async function getRecords(signal) {
  const data = await request("GET", "/stats/records", { signal });
  if (!isRecordList(data?.items)) throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать личные рекорды.");
  return data;
}

export const getProgress = (exerciseId, signal, period) =>
  request("GET", "/stats/exercises/" + encodeURIComponent(exerciseId) + "/progress" + periodQuery(period), { signal });

// Use the original decimal digits for display, even if the total exceeds Number precision.
function preserveVolume(key, value, context) {
  return key === "volume" ? context?.source ?? value : value;
}

export const getVolume = (signal, period) =>
  request("GET", "/stats/volume" + periodQuery(period), { signal, reviver: preserveVolume });
