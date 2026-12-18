import { ApiError, request } from "./httpClient.js";

function readSettings(data) {
  if (typeof data?.show_weight_to_friends !== "boolean" || typeof data.show_stats_to_friends !== "boolean") {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось прочитать настройки приватности.");
  }
  return {
    show_weight_to_friends: data.show_weight_to_friends,
    show_stats_to_friends: data.show_stats_to_friends,
  };
}

export const authApi = {
  register: json => request("POST", "/auth/register", { json }),
  login: json => request("POST", "/auth/login", { json }),
  logout: csrfToken => request("POST", "/auth/logout", { csrfToken }),
  getMe: onCsrfToken => request("GET", "/users/me", { onCsrfToken }),
  updateProfile: (json, csrfToken) => request("PATCH", "/users/me", { json, csrfToken }),
  getSettings: signal => request("GET", "/users/me/settings", { signal }).then(readSettings),
  updateSettings: (json, csrfToken) => request("PATCH", "/users/me/settings", { json, csrfToken }).then(readSettings),
};
