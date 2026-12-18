import { afterEach, expect, it, vi } from "vitest";
import { getProgress, getSummary, getVolume } from "./statisticsApi.js";
import { formatWeight } from "../app/weight.js";
import { acceptProgressResponse } from "../pages/StatisticsPage.jsx";

afterEach(() => vi.unstubAllGlobals());

it("UT-22 принимает результат текущего запроса и отбрасывает запоздавший", () => {
  expect([2, 1].map(received => acceptProgressResponse(2, received))).toEqual([true, false]);
});

it("R22 передаёт период и сигнал отмены, сохраняя сотые большого объёма", async () => {
  const fetch = vi.fn(async () => new Response('{"volume":214748343225163.53,"unit":"kg_reps"}'));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  const result = await getVolume(signal, { date_to: "2026-10-10", exercise_id: 10 });
  expect(fetch.mock.calls[0][0]).toBe("/api/v1/stats/volume?date_to=2026-10-10");
  expect(fetch.mock.calls[0][1].signal).toBe(signal);
  expect(formatWeight(result.volume).replace(/\s/g, "")).toBe("214748343225163,53");
});

it("запрашивает сводку и прогресс за всё время с возможностью отмены", async () => {
  const fetch = vi.fn(async () => Response.json({ workout_count: 0 }));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await getSummary(signal)).toEqual({ workout_count: 0 });
  await getProgress(10, signal);
  expect(fetch.mock.calls.map(([path]) => path)).toEqual(["/api/v1/stats/summary", "/api/v1/stats/exercises/10/progress"]);
  expect(fetch.mock.calls.every(([, options]) => options.method === "GET" && options.signal === signal)).toBe(true);
});

it("передаёт только указанные календарные границы", async () => {
  const fetch = vi.fn(async () => Response.json({ workout_count: 2 }));
  vi.stubGlobal("fetch", fetch);
  await getSummary(undefined, { date_from: "2026-10-09", date_to: "2026-10-10" });
  await getProgress(11, undefined, { date_to: "2026-10-09" });
  await getProgress(11, undefined, { date_from: "2026-10-10" });
  expect(fetch.mock.calls.map(([path]) => path)).toEqual([
    "/api/v1/stats/summary?date_from=2026-10-09&date_to=2026-10-10",
    "/api/v1/stats/exercises/11/progress?date_to=2026-10-09",
    "/api/v1/stats/exercises/11/progress?date_from=2026-10-10",
  ]);
});

it("отличает отсутствующий или неверный счётчик от пустой истории", async () => {
  for (const value of [null, {}, { workout_count: "2" }, { workout_count: -1 }, { workout_count: 1.5 }]) {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json(value)));
    await expect(getSummary()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});
