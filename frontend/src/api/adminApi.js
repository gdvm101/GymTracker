import { ApiError, request } from "./httpClient.js";
import { isExercise } from "./exercisesApi.js";

function isAccount(account) {
  return Number.isSafeInteger(account?.id) && account.id > 0 &&
    typeof account.email === "string" && account.email.trim().length > 0 &&
    ["admin", "user"].includes(account.role) && typeof account.is_blocked === "boolean";
}

export async function listUsers(signal) {
  const accounts = await request("GET", "/admin/users", { signal });
  if (!Array.isArray(accounts) || !accounts.every(isAccount) ||
      new Set(accounts.map(account => account.id)).size !== accounts.length) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать список пользователей.");
  }
  return accounts;
}

export async function setUserStatus(id, blocked, csrfToken) {
  const account = await request("PATCH", "/admin/users/" + id + "/status", {
    json: { is_blocked: blocked }, csrfToken,
  });
  if (!isAccount(account) || account.id !== id || account.is_blocked !== blocked) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось подтвердить статус аккаунта.");
  }
  return account;
}

export function matchesExercise(row, fields) {
  return Object.entries(fields).every(([key, value]) => row[key] === value);
}

export async function createExercise(fields, csrfToken) {
  const row = await request("POST", "/admin/exercises", { json: fields, csrfToken });
  if (!isExercise(row) || !matchesExercise(row, fields)) {
    throw new ApiError(201, "INVALID_RESPONSE", "Не удалось подтвердить добавление упражнения.");
  }
  return row;
}

export async function updateExercise(id, patch, csrfToken) {
  const row = await request("PATCH", "/admin/exercises/" + id, { json: patch, csrfToken });
  if (!isExercise(row) || row.id !== id || !matchesExercise(row, patch)) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось подтвердить изменение упражнения.");
  }
  return row;
}
