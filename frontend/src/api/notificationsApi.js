import { request } from "./httpClient.js";
import { checkedList, isEventTime, isId } from "./socialApi.js";

function isNotification(event) {
  return isId(event?.id) && (event.kind === "achievement_awarded" || event.kind === "friend_request") &&
    typeof event.subject_id === "string" && event.subject_id.trim().length > 0 &&
    typeof event.title === "string" && event.title.trim().length > 0 && isEventTime(event.created_at);
}

export async function listNotifications(signal) {
  return checkedList(await request("GET", "/notifications", { signal }), isNotification);
}
