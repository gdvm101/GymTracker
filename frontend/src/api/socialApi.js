import { ApiError, request } from "./httpClient.js";

export function isEventTime(value) {
  return typeof value === "string" && /T.*(?:Z|[+-]\d{2}:\d{2})$/.test(value) && Number.isFinite(Date.parse(value));
}

export function isAwardList(items) {
  return Array.isArray(items) && items.every(award =>
    typeof award?.code === "string" && award.code.trim().length > 0 &&
    typeof award.title === "string" && award.title.trim().length > 0 &&
    isEventTime(award.awarded_at));
}

export async function listAwards(signal) {
  const awards = await request("GET", "/achievements", { signal });
  if (!isAwardList(awards)) throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать достижения.");
  return awards;
}

export function isId(value) {
  return Number.isSafeInteger(value) && value > 0;
}

export function isPerson(person) {
  return isId(person?.id) && typeof person.name === "string";
}

function isRequest(item, status) {
  return isId(item?.id) && isPerson(item.sender) && isId(item.recipient_id) && item.status === status;
}

export function checkedList(items, valid) {
  if (!Array.isArray(items) || !items.every(valid)) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать список. Повторите загрузку.");
  }
  return items;
}

export async function searchUsers(name, signal) {
  const query = new URLSearchParams({ q: name.trim() });
  let pending;
  const people = await request("GET", "/users/search?" + query, {
    signal,
    onHeaders(headers) {
      pending = new Set(headers.get("X-Pending-Recipients")?.split(","));
    },
  });
  return checkedList(people, isPerson).map(({ id, name }) => ({ id, name, pending: pending.has(String(id)) }));
}

export async function listFriends(signal) {
  return checkedList(await request("GET", "/friends", { signal }), isPerson);
}

export async function listRequests(signal) {
  return checkedList(await request("GET", "/friends/requests", { signal }), item => isRequest(item, "pending"));
}

export async function getFriendProfile(id, signal) {
  const profile = await request("GET", "/users/" + id + "/public", { signal });
  if (!isPerson(profile) || profile.id !== id) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать профиль друга.");
  }
  const { current_weight: weight, workout_count: count } = profile;
  if (weight != null && (!Number.isFinite(weight) || weight <= 0)) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать массу тела.");
  }
  if (Object.hasOwn(profile, "workout_count") && (!Number.isSafeInteger(count) || count < 0)) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать число тренировок.");
  }
  return profile;
}

export async function sendRequest(recipientId, csrfToken) {
  const result = await request("POST", "/friends/requests", { json: { recipient_id: recipientId }, csrfToken });
  if (!isRequest(result, "pending") || result.recipient_id !== recipientId) {
    throw new ApiError(201, "INVALID_RESPONSE", "Не удалось подтвердить отправку запроса.");
  }
  return result;
}

export async function decideRequest(id, action, csrfToken) {
  const result = await request("PATCH", "/friends/requests/" + id, { json: { action }, csrfToken });
  if (!isRequest(result, action === "accept" ? "accepted" : "rejected") || result.id !== id) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось подтвердить обработку запроса.");
  }
  return result;
}

export function removeFriend(id, csrfToken) {
  return request("DELETE", "/friends/" + id, { csrfToken });
}
