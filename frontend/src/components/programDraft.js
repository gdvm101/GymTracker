export function makeProgramDraft(program) {
  return {
    name: program?.name ?? "",
    exercises: (program?.exercises ?? []).map(row => ({
      ...row, key: "saved-" + row.id,
      planned_sets: String(row.planned_sets), planned_reps: String(row.planned_reps),
    })),
  };
}

export function renumber(entries) {
  return entries.map((row, index) => ({ ...row, position: index + 1 }));
}

export function moveEntry(entries, index, offset) {
  const target = index + offset;
  if (target < 0 || target >= entries.length) return entries;
  const moved = [...entries];
  moved.splice(target, 0, ...moved.splice(index, 1));
  return renumber(moved);
}

export function toProgramPayload(draft, revision) {
  const errors = {};
  const name = draft.name.trim();
  if (!name || [...name].length > 120) errors.name = "Введите название длиной от 1 до 120 символов.";
  const exercises = draft.exercises.map((row, index) => {
    const result = { exercise_id: row.exercise_id, position: row.position };
    if (row.id != null) result.id = row.id;
    for (const field of ["planned_sets", "planned_reps"]) {
      const input = row[field].trim();
      const value = Number(input);
      const minimum = field === "planned_sets" ? 1 : 0;
      if (!/^\d+$/.test(input) || value < minimum || value > 2147483647) {
        errors["exercises." + index + "." + field] = "Введите целое число от " + minimum + " до 2147483647.";
      } else result[field] = value;
    }
    return result;
  });
  const payload = { name, exercises };
  if (revision != null) payload.expected_revision = revision;
  return { payload, errors };
}
