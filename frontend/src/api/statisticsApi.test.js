import { afterEach, expect, it, vi } from "vitest";
import { getProgress, getSummary } from "./statisticsApi.js";
import { acceptProgressResponse } from "../pages/StatisticsPage.jsx";

afterEach(() => vi.unstubAllGlobals());

it("UT-22 принимает результат текущего запроса и отбрасывает запоздавший", () => {
  expect([2, 1].map(received => acceptProgressResponse(2, received))).toEqual([true, false]);
});

it("запрашивает сводку и прогресс за всё время с возможностью отмены", async () => {
  const fetch = vi.fn(async () => Response.json({}));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  await getSummary(signal);
  await getProgress(10, signal);
  expect(fetch.mock.calls.map(([path]) => path)).toEqual(["/api/v1/stats/summary", "/api/v1/stats/exercises/10/progress"]);
  expect(fetch.mock.calls.every(([, options]) => options.method === "GET" && options.signal === signal)).toBe(true);
});

it("передаёт только указанные календарные границы", async () => {
  const fetch = vi.fn(async () => Response.json({}));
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
