import { request } from "./httpClient.js";

export const listPrograms = signal => request("GET", "/programs", { signal });
