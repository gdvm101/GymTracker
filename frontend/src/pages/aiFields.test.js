import { expect, it } from "vitest";
import { prepareQuestion } from "./aiFields.js";

const fields = {
  text: "  Каким был мой прогресс?  ", date_from: "2026-10-09", date_to: "2026-10-10",
  period: "custom", goal: " Сила ", duration_min: "45", equipment: "  Гантели  ",
};

it("в каждый режим попадают только его собственные поля", () => {
  expect(prepareQuestion({ ...fields, mode: "text" }).body).toEqual({ mode: "text", text: "Каким был мой прогресс?" });
  expect(prepareQuestion({ ...fields, mode: "history" }).body).toEqual({
    mode: "history", date_from: "2026-10-09", date_to: "2026-10-10",
  });
  expect(prepareQuestion({ ...fields, mode: "sample" }).body).toEqual({
    mode: "sample", goal: "Сила", duration_min: 45, equipment: "Гантели",
  });
});

it("разрешает одну границу периода, все даты и пример без оборудования", () => {
  expect(prepareQuestion({ ...fields, mode: "history", date_to: "" }).body)
    .toEqual({ mode: "history", date_from: "2026-10-09" });
  expect(prepareQuestion({ ...fields, mode: "history", period: "all" }).body).toEqual({ mode: "history" });
  expect(prepareQuestion({ ...fields, mode: "sample", equipment: " " }).body)
    .toEqual({ mode: "sample", goal: "Сила", duration_min: 45 });
});

it("проверяет длину после обрезки пробелов, порядок дат и целые минуты", () => {
  expect(prepareQuestion({ mode: "text", text: " А".repeat(500) }).errors).toEqual({});
  expect(prepareQuestion({ mode: "text", text: "Я".repeat(1001) }).errors.text).toBeTruthy();
  expect(prepareQuestion({ ...fields, mode: "history", date_from: "2026-10-11" }).errors.date_to).toBeTruthy();
  for (const duration_min of ["", "0", "181", "15.5"]) {
    expect(prepareQuestion({ ...fields, mode: "sample", duration_min }).errors.duration_min).toBeTruthy();
  }
  expect(prepareQuestion({ ...fields, mode: "sample", goal: " ", equipment: "Я".repeat(201) }).errors)
    .toMatchObject({ goal: expect.any(String), equipment: expect.any(String) });
});
