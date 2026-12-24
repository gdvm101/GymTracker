import { ApiError, request } from "./httpClient.js";
import { checkedList, isId, isPerson } from "./socialApi.js";
import { periodQuery } from "./statisticsApi.js";

function isGroup(group) {
  return isId(group?.id) && typeof group.name === "string" && group.name.trim().length > 0 &&
    typeof group.joined === "boolean";
}

export async function listGroups(signal) {
  return checkedList(await request("GET", "/groups", { signal }), isGroup);
}

export async function createGroup(name, csrfToken) {
  const group = await request("POST", "/groups", { json: { name: name.trim() }, csrfToken });
  if (!isGroup(group) || !group.joined) {
    throw new ApiError(201, "INVALID_RESPONSE", "Не удалось подтвердить создание группы.");
  }
  return group;
}

export function joinGroup(id, csrfToken) {
  return request("POST", "/groups/" + id + "/membership", { csrfToken });
}

export function leaveGroup(id, csrfToken) {
  return request("DELETE", "/groups/" + id + "/membership", { csrfToken });
}

export async function listMembers(id, signal) {
  return checkedList(await request("GET", "/groups/" + id + "/members", { signal }), isPerson);
}

export async function getRanking(id, period, signal) {
  const rows = await request("GET", "/groups/" + id + "/ranking" + periodQuery(period), { signal });
  return checkedList(rows, (row, index) => row?.place === index + 1 && isPerson(row.user) &&
    Number.isSafeInteger(row.workout_count) && row.workout_count >= 0);
}
