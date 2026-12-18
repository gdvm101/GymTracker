import { afterEach, expect, it, vi } from "vitest";
import { getRecords, isRecordList } from "./statisticsApi.js";
import { saveWorkout } from "./workoutsApi.js";

const record = { exercise_id: 10, exercise_name: "Жим гантелей", max_weight: 34.25 };
afterEach(() => vi.unstubAllGlobals());

it("R26 запрашивает максимумы за всё время без параметров и принимает отмену", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json({ items: [record] }));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await getRecords(signal)).toEqual({ items: [record] });
  expect(fetch.mock.calls[0][0]).toBe("/api/v1/stats/records");
  expect(fetch.mock.calls[0][1]).toMatchObject({ method: "GET", signal });
});

it("отличает пустую историю и нулевой максимум от неверного ответа", async () => {
  expect(isRecordList([])).toBe(true);
  expect(isRecordList([{ ...record, max_weight: 0 }])).toBe(true);
  for (const invalid of [null, [null], [{ ...record, exercise_id: -1 }], [{ ...record, max_weight: "34" }]]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ items: invalid })));
    await expect(getRecords()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

it("R15 возвращает рекорды подтверждённой записи вместе с её идентификатором", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json({ id: 17, new_records: [record] }, { status: 201 }));
  vi.stubGlobal("fetch", fetch);
  expect(await saveWorkout({ date: "2026-10-10" }, "csrf")).toEqual({ id: 17, new_records: [record] });
  expect(fetch).toHaveBeenCalledTimes(1);
});
