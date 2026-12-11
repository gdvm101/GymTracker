import { describe, expect, it } from "vitest";
import { makeProgramDraft, moveEntry, renumber, toProgramPayload } from "./programDraft.js";

const saved = {
  id: 5, name: "База", revision: "a".repeat(64),
  exercises: [{ id: 11, exercise_id: 10, name: "Жим", planned_sets: 3, planned_reps: 10, position: 2 },
    { id: 12, exercise_id: 11, name: "Тяга", planned_sets: 2, planned_reps: 12, position: 4 }],
};

describe("Черновик программы", () => {
  it("сохраняет id исходных строк и исходные позиции при переименовании", () => {
    const draft = makeProgramDraft(saved);
    draft.name = "  После перерыва ";
    const { payload, errors } = toProgramPayload(draft, saved.revision);
    expect(errors).toEqual({});
    expect(payload.name).toBe("После перерыва");
    expect(payload.expected_revision).toBe(saved.revision);
    expect(payload.exercises[0]).toEqual({ id: 11, exercise_id: 10, planned_sets: 3, planned_reps: 10, position: 2 });
  });
  it("переставляет строки без потери id и нумерует оставшиеся после удаления", () => {
    const { exercises } = makeProgramDraft(saved);
    expect(moveEntry(exercises, 1, -1).map(row => [row.id, row.position])).toEqual([[12, 1], [11, 2]]);
    expect(renumber(exercises.slice(1))[0].position).toBe(1);
    expect(exercises[1].position).toBe(4);
  });
  it("указывает путь ошибочного поля и принимает план 1×0", () => {
    const draft = makeProgramDraft(saved);
    draft.exercises[1].planned_sets = "1,5";
    draft.exercises[1].planned_reps = "-1";
    expect(Object.keys(toProgramPayload(draft).errors)).toEqual(["exercises.1.planned_sets", "exercises.1.planned_reps"]);
    draft.exercises[1].planned_sets = "1";
    draft.exercises[1].planned_reps = "0";
    expect(toProgramPayload(draft).payload.exercises[1]).toMatchObject({ planned_sets: 1, planned_reps: 0 });
  });
  it("создаёт пустой план одним запросом и оставляет служебный ключ в браузере", () => {
    const draft = { name: "Грудь", exercises: [] };
    expect(toProgramPayload(draft)).toEqual({ errors: {}, payload: draft });
    draft.exercises.push({ key: "new-1", name: "Жим", exercise_id: 10, planned_sets: "1", planned_reps: "0", position: 1 });
    expect(toProgramPayload(draft).payload.exercises[0]).toEqual({ exercise_id: 10, planned_sets: 1, planned_reps: 0, position: 1 });
    expect(toProgramPayload({ ...draft, name: "  " }).errors.name).toBeTruthy();
  });
});
