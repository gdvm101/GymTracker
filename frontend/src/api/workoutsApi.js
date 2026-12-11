import { ApiError, request } from "./httpClient.js";

export const listWorkouts = signal => request("GET", "/workouts", { signal });
export const getWorkout = (id, signal) => request("GET", "/workouts/" + encodeURIComponent(id), { signal });
export async function saveWorkout(json, csrfToken) {
  const saved = await request("POST", "/workouts", { json, csrfToken });
  if (!Number.isInteger(saved?.id) || saved.id <= 0) {
    throw new ApiError(0, "INVALID_RESPONSE", "Не удалось подтвердить сохранение тренировки.");
  }
  return saved;
}
