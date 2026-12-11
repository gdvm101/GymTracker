import { request } from "./httpClient.js";

export const listExercises = signal => request("GET", "/exercises", { signal });
