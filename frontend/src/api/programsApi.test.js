import { afterEach, expect, it, vi } from "vitest";
import { addExercise, updateExercise, removeExercise } from "./programsApi.js";

afterEach(() => vi.unstubAllGlobals());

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
