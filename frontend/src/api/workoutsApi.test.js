import { afterEach, expect, it, vi } from "vitest";
import { deleteWorkout, historyQuery, listWorkouts, saveWorkout, updateWorkout } from "./workoutsApi.js";

afterEach(() => vi.unstubAllGlobals());

it("передаёт в историю только выбранные границы и упражнение", () => {
  expect(historyQuery()).toBe("");
  expect(historyQuery({ date_to: "2026-10-10", exercise_id: "", user_id: 8 })).toBe("?date_to=2026-10-10");
  expect(historyQuery({ date_from: "2026-10-10", date_to: "", exercise_id: 10 })).toBe("?date_from=2026-10-10&exercise_id=10");
  expect(historyQuery({ exercise_id: "10&user_id=2" })).toBe("?exercise_id=10%26user_id%3D2");
});

it("передаёт сигнал отмены и оставляет запросы без фильтров доступными", async () => {
  const fetch = vi.fn(async () => Response.json({ items: [] }));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  await listWorkouts(signal, { date_from: "2026-10-10", date_to: "2026-10-11", exercise_id: "10" });
  await listWorkouts(signal);
  const request = expect.objectContaining({ method: "GET", signal });
  expect(fetch).toHaveBeenNthCalledWith(1, "/api/v1/workouts?date_from=2026-10-10&date_to=2026-10-11&exercise_id=10", request);
  expect(fetch).toHaveBeenNthCalledWith(2, "/api/v1/workouts", request);
});

it("определяет успешный ответ без ID как неподтверждённое сохранение", async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(Response.json({}))
    .mockResolvedValueOnce(Response.json({ id: 14 }, { status: 201 }));
  vi.stubGlobal("fetch", fetch);
  await expect(saveWorkout({}, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  await expect(saveWorkout({}, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  await expect(saveWorkout({}, "token")).resolves.toMatchObject({ id: 14 });
  expect(fetch).toHaveBeenCalledTimes(3);
});

it("отправляет PATCH с CSRF и проверяет номер тренировки в ответе", async () => {
  const saved = { id: 14, comment: null, exercises: [{ id: 2 }] };
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json({ ...saved, id: 15 }))
    .mockResolvedValueOnce(Response.json(saved));
  vi.stubGlobal("fetch", fetch);
  await expect(updateWorkout(14, { comment: null }, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  expect(fetch).toHaveBeenCalledTimes(1);
  await expect(updateWorkout(14, { comment: null }, "token")).resolves.toEqual(saved);
  expect(fetch).toHaveBeenCalledWith("/api/v1/workouts/14", expect.objectContaining({
    method: "PATCH", body: JSON.stringify({ comment: null }),
    headers: expect.objectContaining({ "X-CSRF-Token": "token" }),
  }));
});

it("удаляет одну тренировку с CSRF и принимает пустой ответ 204", async () => {
  const fetch = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetch);
  await expect(deleteWorkout(14, "token")).resolves.toBeNull();
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch).toHaveBeenCalledWith("/api/v1/workouts/14", expect.objectContaining({
    method: "DELETE", body: undefined, credentials: "same-origin",
    headers: expect.objectContaining({ "X-CSRF-Token": "token" }),
  }));
});

it("передаёт обрыв связи вызывающему коду после одной попытки удаления", async () => {
  const fetch = vi.fn().mockRejectedValue(new TypeError("offline"));
  vi.stubGlobal("fetch", fetch);
  await expect(deleteWorkout(14, "token")).rejects.toMatchObject({ code: "NETWORK_ERROR" });
  expect(fetch).toHaveBeenCalledTimes(1);
});
