import { afterEach, expect, it, vi } from "vitest";
import { formatAwardDate } from "../app/calendar.js";
import { isAwardList, listAwards } from "./socialApi.js";
import { saveWorkout } from "./workoutsApi.js";

const first = { code: "workout_1", title: "Первая тренировка", awarded_at: "2026-12-01T22:30:00Z" };
afterEach(() => vi.unstubAllGlobals());

it("R27 запрашивает награды текущей сессии без параметров", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json([first]));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await listAwards(signal)).toEqual([first]);
  expect(fetch.mock.calls[0][0]).toBe("/api/v1/achievements");
  expect(fetch.mock.calls[0][1]).toMatchObject({ method: "GET", signal, credentials: "same-origin" });
});

it("пустой список допустим, для достижения нужны код, название и момент выдачи", async () => {
  expect(isAwardList([])).toBe(true);
  expect(isAwardList([{ ...first, awarded_at: "2026-12-02T01:30:00.123456+03:00" }])).toBe(true);
  for (const invalid of [{ items: [] }, [null], [{ ...first, code: "" }], [{ ...first, title: " " }],
    [{ ...first, awarded_at: "2026-12-01" }], [{ ...first, awarded_at: "invalid" }]]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(invalid)));
    await expect(listAwards()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

it("показывает календарный день выдачи в часовом поясе GymTracker", () => {
  expect(formatAwardDate(first.awarded_at, "Europe/Moscow")).toBe("02.12.2026");
  expect(formatAwardDate(first.awarded_at, "UTC")).toBe("01.12.2026");
});

it("подтверждение R15 сохраняет одновременно выданную награду и рекорд", async () => {
  const result = { id: 18, new_records: [{ exercise_id: 10, exercise_name: "Жим гантелей", max_weight: 34 }],
    new_achievements: [first] };
  const fetch = vi.fn().mockResolvedValue(Response.json(result, { status: 201 }));
  vi.stubGlobal("fetch", fetch);
  expect(await saveWorkout({ date: "2026-12-02" }, "csrf")).toEqual(result);
  expect(fetch).toHaveBeenCalledTimes(1);
});
