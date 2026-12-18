import { afterEach, expect, it, vi } from "vitest";
import { addWeight, listWeights, updateWeight } from "./weightApi.js";

const row = { id: 2, measured_on: "2026-10-09", weight: 70.25 };
afterEach(() => vi.unstubAllGlobals());

it("R23 читает ряд за указанные даты, R24/R25 отправляют только поля формы и CSRF", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json([row]))
    .mockResolvedValueOnce(Response.json(row, { status: 201 })).mockResolvedValueOnce(Response.json(row));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await listWeights(signal, { date_to: row.measured_on })).toEqual([row]);
  const fields = { weight: row.weight, measured_on: row.measured_on };
  await addWeight(fields, "token");
  await updateWeight(row.id, { weight: row.weight }, "token");
  const [read, create, edit] = fetch.mock.calls;
  expect(read[0]).toBe("/api/v1/stats/body-weight?date_to=2026-10-09");
  expect(read[1].signal).toBe(signal);
  expect(read[1].headers["X-CSRF-Token"]).toBeUndefined();
  expect(create[0]).toBe("/api/v1/body-weight");
  expect(create[1]).toMatchObject({ method: "POST", headers: { "X-CSRF-Token": "token" }, body: JSON.stringify(fields) });
  expect(edit[0]).toBe("/api/v1/body-weight/2");
  expect(edit[1]).toMatchObject({ method: "PATCH", headers: { "X-CSRF-Token": "token" }, body: '{"weight":70.25}' });
});

it("обрабатывает неполный ответ записи и неверную форму списка как ошибки", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json({}))
    .mockResolvedValueOnce(Response.json({ items: [row] })).mockResolvedValueOnce(Response.json([{ ...row, weight: "70" }]));
  vi.stubGlobal("fetch", fetch);
  await expect(addWeight({ weight: 70 }, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  await expect(listWeights()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  await expect(listWeights()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
});
