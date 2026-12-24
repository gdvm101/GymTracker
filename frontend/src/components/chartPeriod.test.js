import { expect, it } from "vitest";
import { allTime, describePeriod, lastDays, periodChoice, periodError } from "./chartPeriod.js";

it("восстанавливает выбор по датам из ссылки на историю", () => {
  const now = new Date(2026, 9, 11);
  expect(periodChoice(allTime, now)).toBe("all");
  expect(periodChoice(lastDays(7, now), now)).toBe("7");
  expect(periodChoice(lastDays(30, now), now)).toBe("30");
  expect(periodChoice({ date_from: "", date_to: "2026-10-10" }, now)).toBe("custom");
  expect(periodChoice(lastDays(7, now), new Date(2026, 9, 12))).toBe("custom");
});

it("включает текущий календарный день в семь дней на границе года", () => {
  const today = new Date(2027, 0, 3, 0, 10);
  expect(lastDays(7, today)).toEqual({ date_from: "2026-12-28", date_to: "2027-01-03" });
  expect(today.getDate()).toBe(3);
});

it("отсчитывает тридцать дней через 29 февраля", () => {
  expect(lastDays(30, new Date(2024, 2, 1, 23, 59))).toEqual({ date_from: "2024-02-01", date_to: "2024-03-01" });
});

it("разрешает один день и открытую границу периода", () => {
  const day = "2026-10-10";
  for (const [from, to, label] of [[day, day, "10.10.2026"], [day, "", "С 10.10.2026"], ["", day, "По 10.10.2026"]]) {
    const period = { date_from: from, date_to: to };
    expect(periodError(period)).toEqual({});
    expect(describePeriod(period)).toBe(label);
  }
});

it("показывает применённые границы или весь период", () => {
  expect(describePeriod(allTime)).toBe("За всё время");
  expect(describePeriod({ date_from: "2026-10-09", date_to: "2026-10-10" })).toBe("09.10.2026 — 10.10.2026");
});

it("отмечает поле с неверной датой и отклоняет пустой или обратный пользовательский диапазон", () => {
  expect(periodError(allTime)).toHaveProperty("date_from");
  expect(periodError({ date_from: "2026-02-29", date_to: "" })).toHaveProperty("date_from");
  expect(periodError({ date_from: "", date_to: "2026-13-01" })).toHaveProperty("date_to");
  expect(periodError({ date_from: "2026-10-11", date_to: "2026-10-10" })).toHaveProperty("date_to");
});
