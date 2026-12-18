import { ApiError, request } from "./httpClient.js";

export async function listPrograms(signal) {
  const rows = await request("GET", "/programs", { signal });
  if (!Array.isArray(rows) || rows.some(row => !Number.isSafeInteger(row?.id) || row.id < 1)) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать список программ.");
  }
  return rows;
}

export const getProgram = (id, signal) => request("GET", "/programs/" + id, { signal });
export const createProgram = (json, csrfToken) => request("POST", "/programs", { json, csrfToken });
export const updateProgram = (id, json, csrfToken) => request("PATCH", "/programs/" + id, { json, csrfToken });
export const deleteProgram = (id, csrfToken) => request("DELETE", "/programs/" + id, { csrfToken });

const entries = programId => "/programs/" + programId + "/exercises";
export const addExercise = (programId, json, csrfToken) =>
  request("POST", entries(programId), { json, csrfToken });
export const updateExercise = (programId, entryId, json, csrfToken) =>
  request("PATCH", entries(programId) + "/" + entryId, { json, csrfToken });
export const removeExercise = (programId, entryId, csrfToken) =>
  request("DELETE", entries(programId) + "/" + entryId, { csrfToken });
