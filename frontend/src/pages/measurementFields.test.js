import { expect, it } from "vitest";
import { measurementToday } from "../app/calendar.js";
import { measurementChanges, measurementDraft } from "./measurementFields.js";

const day = "2026-10-10";
const row = { id: 9, measured_on: day, weight: 70.25 };

it("передаёт только изменённые поля и принимает обе десятичные записи", () => {
  const draft = measurementDraft(row);
  expect(draft.weight).toBe("70,25");
  expect(measurementChanges({ ...draft, weight: "70.250" }, row, day).patch).toEqual({});
  expect(measurementChanges({ ...draft, weight: "69,8" }, row, day).patch).toEqual({ weight: 69.8 });
  expect(measurementChanges({ ...draft, measured_on: "2026-10-09" }, row, day).patch).toEqual({ measured_on: "2026-10-09" });
  expect(measurementChanges(draft, null, day)).toEqual({ patch: { measured_on: day, weight: 70.25 }, errors: {} });
});

it("помечает ошибки даты и массы в каждом поле", () => {
  for (const weight of ["", "0", "-1", "1,235", "10000", "1e2"]) {
    expect(measurementChanges({ measured_on: "2026-10-11", weight }, null, day).errors).toMatchObject({
      measured_on: expect.any(String), weight: expect.any(String),
    });
  }
  expect(measurementChanges({ measured_on: "2026-02-29", weight: ".01" }, null, day).errors.measured_on).toBeTruthy();
});

it("использует календарный день сервера по обе стороны полуночи", () => {
  const instant = new Date("2026-10-09T21:00:00Z");
  expect(measurementToday(instant, "Europe/Moscow")).toBe("2026-10-10");
  expect(measurementToday(instant, "America/New_York")).toBe("2026-10-09");
});
