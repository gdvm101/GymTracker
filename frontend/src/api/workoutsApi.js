import { ApiError, request } from "./httpClient.js";
import { periodQuery } from "./statisticsApi.js";

export function historyQuery(filters = {}) {
  const query = new URLSearchParams(periodQuery(filters));
  if (filters.exercise_id) query.set("exercise_id", filters.exercise_id);
  return query.size ? "?" + query.toString() : "";
}

export const listWorkouts = (signal, filters) => request("GET", "/workouts" + historyQuery(filters), { signal });
export const getWorkout = (id, signal) => request("GET", "/workouts/" + encodeURIComponent(id), { signal });
export const deleteWorkout = (id, csrfToken) => request("DELETE", "/workouts/" + encodeURIComponent(id), { csrfToken });

export async function updateWorkout(id, json, csrfToken) {
  const saved = await request("PATCH", "/workouts/" + encodeURIComponent(id), { json, csrfToken });
  if (saved?.id !== id || !Array.isArray(saved.exercises)) {
    throw new ApiError(0, "INVALID_RESPONSE", "Не удалось подтвердить изменение тренировки.");
  }
  return saved;
}

export async function saveWorkout(json, csrfToken) {
  const saved = await request("POST", "/workouts", { json, csrfToken });
  if (!Number.isInteger(saved?.id) || saved.id <= 0) {
    throw new ApiError(0, "INVALID_RESPONSE", "Не удалось подтвердить сохранение тренировки.");
  }
  return saved;
}
