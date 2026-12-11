import { request } from "./httpClient.js";

export const listPrograms = signal => request("GET", "/programs", { signal });
export const getProgram = (id, signal) => request("GET", "/programs/" + id, { signal });
export const createProgram = (json, csrfToken) => request("POST", "/programs", { json, csrfToken });
export const updateProgram = (id, json, csrfToken) => request("PATCH", "/programs/" + id, { json, csrfToken });

const entries = programId => "/programs/" + programId + "/exercises";
export const addExercise = (programId, json, csrfToken) =>
  request("POST", entries(programId), { json, csrfToken });
export const updateExercise = (programId, entryId, json, csrfToken) =>
  request("PATCH", entries(programId) + "/" + entryId, { json, csrfToken });
export const removeExercise = (programId, entryId, csrfToken) =>
  request("DELETE", entries(programId) + "/" + entryId, { csrfToken });
