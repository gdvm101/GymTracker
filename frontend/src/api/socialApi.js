import { ApiError, request } from "./httpClient.js";

export function isAwardList(items) {
  return Array.isArray(items) && items.every(award =>
    typeof award?.code === "string" && award.code.trim().length > 0 &&
    typeof award.title === "string" && award.title.trim().length > 0 &&
    typeof award.awarded_at === "string" && /T.*(?:Z|[+-]\d{2}:\d{2})$/.test(award.awarded_at) &&
    Number.isFinite(Date.parse(award.awarded_at)));
}

export async function listAwards(signal) {
  const awards = await request("GET", "/achievements", { signal });
  if (!isAwardList(awards)) throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать достижения.");
  return awards;
}
