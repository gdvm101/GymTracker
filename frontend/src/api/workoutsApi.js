import { ApiError, request } from "./httpClient.js";

export function listWorkouts(signal, filters = {}) {
  const params = new URLSearchParams();
  for (const key of ["date_from", "date_to", "exercise_id"]) {
    if (filters[key]) params.set(key, filters[key]);
  }
  return request("GET", params.size ? "/workouts?" + params : "/workouts", { signal });
}

export const deleteWorkout = (id, csrfToken) => request("DELETE", "/workouts/" + encodeURIComponent(id), { csrfToken });

export async function updateWorkout(id, json, csrfToken) {
  const saved = await request("PATCH", "/workouts/" + encodeURIComponent(id), { json, csrfToken });
  if (saved?.id !== id) {
    throw new ApiError(0, "INVALID_RESPONSE", "Не удалось подтвердить изменение тренировки.");
  }
  return saved;
}

export const getWorkout = (id, signal) => request("GET", "/workouts/" + encodeURIComponent(id), { signal });
export async function saveWorkout(json, csrfToken) {
  const saved = await request("POST", "/workouts", { json, csrfToken });
  if (!Number.isInteger(saved?.id) || saved.id <= 0) {
    throw new ApiError(0, "INVALID_RESPONSE", "Не удалось подтвердить сохранение тренировки.");
  }
  return saved;
}
