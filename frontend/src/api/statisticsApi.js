import { request } from "./httpClient.js";

function periodQuery({ date_from, date_to } = {}) {
  const query = new URLSearchParams();
  if (date_from) query.set("date_from", date_from);
  if (date_to) query.set("date_to", date_to);
  return query.size ? "?" + query.toString() : "";
}

export const getSummary = (signal, period) => request("GET", "/stats/summary" + periodQuery(period), { signal });
export const getProgress = (exerciseId, signal, period) =>
  request("GET", "/stats/exercises/" + encodeURIComponent(exerciseId) + "/progress" + periodQuery(period), { signal });
