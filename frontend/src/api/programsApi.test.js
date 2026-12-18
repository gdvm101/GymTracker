import { afterEach, expect, it, vi } from "vitest";
import { addExercise, deleteProgram, listPrograms, updateExercise, removeExercise } from "./programsApi.js";

afterEach(() => vi.unstubAllGlobals());

it("удаляет всю программу одним запросом с CSRF и принимает пустой ответ", async () => {
  const fetch = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetch);
  expect(await deleteProgram(15, "token")).toBeNull();
  expect(fetch).toHaveBeenCalledTimes(1);
  const [url, options] = fetch.mock.calls[0];
  expect(url).toBe("/api/v1/programs/15");
  expect(options.method).toBe("DELETE");
  expect(options.headers["X-CSRF-Token"]).toBe("token");
  expect(options.body).toBeUndefined();
});

it.each([403, 404, 503])("передаёт ошибку %i без повторной отправки DELETE", async status => {
  const fetch = vi.fn().mockResolvedValue(Response.json({ error: { code: "FAILED" } }, { status }));
  vi.stubGlobal("fetch", fetch);
  await expect(deleteProgram(15, "token")).rejects.toMatchObject({ status, code: "FAILED" });
  expect(fetch).toHaveBeenCalledTimes(1);
});

it("отличает повреждённый ответ от пустого списка при проверке удаления", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json([{ name: "План" }]))
    .mockResolvedValueOnce(Response.json([]));
  vi.stubGlobal("fetch", fetch);
  await expect(listPrograms()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  await expect(listPrograms()).resolves.toEqual([]);
});

it("отправляет точечные команды с CSRF и возвращает актуальный план", async () => {
  const fetch = vi.fn(async () => Response.json({ id: 5, exercises: [] }));
  vi.stubGlobal("fetch", fetch);
  const item = { exercise_id: 10, planned_sets: 3, planned_reps: 10, position: 1 };
  await addExercise(5, item, "token");
  await updateExercise(5, 21, { planned_reps: 8 }, "token");
  expect(await removeExercise(5, 21, "token")).toEqual({ id: 5, exercises: [] });
  expect(fetch.mock.calls.map(([url, options]) => [url, options.method, options.headers["X-CSRF-Token"], options.body])).toEqual([
    ["/api/v1/programs/5/exercises", "POST", "token", JSON.stringify(item)],
    ["/api/v1/programs/5/exercises/21", "PATCH", "token", '{"planned_reps":8}'],
    ["/api/v1/programs/5/exercises/21", "DELETE", "token", undefined],
  ]);
});
