import { ApiError, request } from "./httpClient.js";

export function isExercise(row) {
  return Number.isSafeInteger(row?.id) && row.id > 0 &&
    typeof row.name === "string" && row.name.trim().length > 0 &&
    (row.description === null || typeof row.description === "string") &&
    ["external", "bodyweight"].includes(row.load_type);
}

export async function listExercises(signal) {
  const data = await request("GET", "/exercises", { signal });
  if (!Array.isArray(data?.items) || !data.items.every(isExercise) ||
      new Set(data.items.map(item => item.id)).size !== data.items.length) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать справочник упражнений.");
  }
  return data;
}
