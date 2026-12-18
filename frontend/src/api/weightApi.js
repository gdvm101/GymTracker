import { ApiError, request } from "./httpClient.js";
import { isCalendarDate } from "../app/calendar.js";
import { periodQuery } from "./statisticsApi.js";

function validRow(row) {
  return Number.isSafeInteger(row?.id) && row.id > 0 && typeof row.measured_on === "string" &&
    isCalendarDate(row.measured_on) && Number.isFinite(row.weight) && row.weight > 0;
}

function checkRow(row) {
  if (!validRow(row)) throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать измерение.");
  return row;
}

export async function listWeights(signal, period) {
  const rows = await request("GET", "/stats/body-weight" + periodQuery(period), { signal });
  if (!Array.isArray(rows) || !rows.every(validRow)) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать журнал измерений.");
  }
  return rows;
}

export const addWeight = (json, csrfToken) => request("POST", "/body-weight", { json, csrfToken }).then(checkRow);
export const updateWeight = (id, json, csrfToken) =>
  request("PATCH", "/body-weight/" + encodeURIComponent(id), { json, csrfToken }).then(checkRow);
