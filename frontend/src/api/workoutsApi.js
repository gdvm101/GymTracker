import { request } from "./httpClient.js";

export const listWorkouts = signal => request("GET", "/workouts", { signal });
