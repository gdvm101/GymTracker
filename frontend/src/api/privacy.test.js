import { afterEach, expect, it, vi } from "vitest";
import { authApi } from "./authApi.js";
import { getFriendProfile } from "./socialApi.js";

const settings = { show_weight_to_friends: false, show_stats_to_friends: true };
const person = { id: 8, name: "Иван" };

afterEach(() => vi.unstubAllGlobals());

it("R06 запрашивает настройки текущего сеанса и поддерживает отмену", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json(settings));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await authApi.getSettings(signal)).toEqual(settings);
  expect(fetch.mock.calls[0][0]).toBe("/api/v1/users/me/settings");
  expect(fetch.mock.calls[0][1]).toMatchObject({ method: "GET", signal, credentials: "same-origin" });
});

it("R07 передаёт явный запрет отдельно от второго флага", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json(settings));
  vi.stubGlobal("fetch", fetch);
  expect(await authApi.updateSettings({ show_weight_to_friends: false }, "csrf")).toEqual(settings);
  const [url, options] = fetch.mock.calls[0];
  expect(url).toBe("/api/v1/users/me/settings");
  expect(options.method).toBe("PATCH");
  expect(options.headers["X-CSRF-Token"]).toBe("csrf");
  expect(JSON.parse(options.body)).toEqual({ show_weight_to_friends: false });
});

it("проверяет оба логических значения перед показом настроек и подтверждением записи", async () => {
  for (const data of [null, {}, { show_weight_to_friends: true }, { ...settings, show_stats_to_friends: 0 },
    { ...settings, show_weight_to_friends: "false" }]) {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => Response.json(data)));
    await expect(authApi.getSettings()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
    await expect(authApi.updateSettings(settings, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

it("R34 различает закрытые показатели, пустую массу и ноль тренировок", async () => {
  for (const metrics of [{}, { current_weight: null }, { workout_count: 0 }, { current_weight: 70.5, workout_count: 2 }]) {
    const data = { ...person, ...metrics };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(data)));
    expect(await getFriendProfile(person.id)).toEqual(data);
  }
});

it("отклоняет недопустимые значения показателей в карточке", async () => {
  for (const metrics of [{ current_weight: 0 }, { current_weight: "70.5" }, { workout_count: null },
    { workout_count: -1 }, { workout_count: 1.5 }]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ ...person, ...metrics })));
    await expect(getFriendProfile(person.id)).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});
