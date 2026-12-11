import { expect, it } from "vitest";
import { profileChanges, profileDraft } from "./profileFields.js";

const draft = profileDraft({ name: "А", height: null, current_weight: 70.5, goal: "Сила" });
it("отправляет только изменённые поля и переводит запятую в число", () => {
  expect(profileChanges({ ...draft, height: "180,5", current_weight: "70,25" }, draft))
    .toEqual({ patch: { height: 180.5, current_weight: 70.25 }, errors: {} });
  expect(profileChanges({ ...draft, goal: "", current_weight: "" }, draft).patch)
    .toEqual({ goal: null, current_weight: null });
});
it("отклоняет недопустимые размеры до отправки", () => {
  for (const [key, input] of [["height", "0"], ["height", "180.01"], ["current_weight", "-1"], ["current_weight", "10000"]]) {
    expect(profileChanges({ ...draft, [key]: input }, draft).errors[key]).toBeTruthy();
  }
});
