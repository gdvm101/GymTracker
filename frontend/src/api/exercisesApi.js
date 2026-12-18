import { ApiError, request } from "./httpClient.js";

export function isExercise(row) {
  return Number.isSafeInteger(row?.id) && row.id > 0 &&
    typeof row.name === "string" && row.name.trim().length > 0 &&
    (row.description === null || typeof row.description === "string") &&
    ["external", "bodyweight"].includes(row.load_type);
}

export async function listExercises(signal, search = "") {
  const term = search.trim();
  const query = term ? "?" + new URLSearchParams({ search: term }) : "";
  const data = await request("GET", "/exercises" + query, { signal });
  if (!Array.isArray(data?.items) || !data.items.every(isExercise) ||
      new Set(data.items.map(item => item.id)).size !== data.items.length) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать справочник упражнений.");
  }
  return data;
}

export async function getExercise(id, signal) {
  const item = await request("GET", "/exercises/" + encodeURIComponent(id), { signal });
  if (!isExercise(item) || item.id !== id) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать карточку упражнения.");
  }
  return item;
}
