import { request } from "./httpClient.js";

export const getSummary = signal => request("GET", "/stats/summary", { signal });
