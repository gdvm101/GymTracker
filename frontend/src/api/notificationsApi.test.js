import { afterEach, expect, it, vi } from "vitest";
import { listNotifications } from "./notificationsApi.js";

const event = {
  id: 9, kind: "friend_request", subject_id: "12", title: "Запрос в друзья", created_at: "2026-10-09T15:40:00Z",
};

afterEach(() => vi.unstubAllGlobals());

it("R46 читает события сеанса без параметров и сохраняет порядок сервера", async () => {
  const award = {
    id: 4, kind: "achievement_awarded", subject_id: "workout_1", title: "Первая тренировка",
    created_at: "2026-10-09T17:10:00+03:00",
  };
  const fetch = vi.fn().mockResolvedValueOnce(Response.json([])).mockResolvedValueOnce(Response.json([event, award]));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await listNotifications(signal)).toEqual([]);
  expect(await listNotifications(signal)).toEqual([event, award]);
  expect(fetch).toHaveBeenCalledWith("/api/v1/notifications", expect.objectContaining({
    method: "GET", signal, credentials: "same-origin",
  }));
});

it("отклоняет неизвестное событие, неполное сообщение и дату без часового пояса", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  for (const change of [{ id: 0 }, { kind: "other" }, { subject_id: 12 }, { title: " " },
    { created_at: "2026-10-09T15:40:00" }]) {
    fetch.mockResolvedValueOnce(Response.json([{ ...event, ...change }]));
    await expect(listNotifications()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});
