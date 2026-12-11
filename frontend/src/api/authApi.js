import { request } from "./httpClient.js";

export const authApi = {
  register: json => request("POST", "/auth/register", { json }),
  login: json => request("POST", "/auth/login", { json }),
  logout: csrfToken => request("POST", "/auth/logout", { csrfToken }),
  getMe: onCsrfToken => request("GET", "/users/me", { onCsrfToken }),
  updateProfile: (json, csrfToken) => request("PATCH", "/users/me", { json, csrfToken }),
};
