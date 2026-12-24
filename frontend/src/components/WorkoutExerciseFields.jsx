import FormField from "./FormField.jsx";

export default function WorkoutExerciseFields({ entry, index, errors, onChange, onAddSet, onRemoveSet, onRemove }) {
  const path = "exercises." + index;
  const titleId = "workout-entry-" + entry.key;
  return <section className="workout-entry" aria-labelledby={titleId}>
    <div className="workout-entry-heading">
      <h3 id={titleId}><span className="entry-number" aria-hidden="true">{entry.position ?? index + 1}</span> {entry.name}</h3>
      <button type="button" className="text-action remove-exercise" name={path + ".exercise_id"}
        onClick={onRemove}>Удалить упражнение</button>
    </div>
    {errors[path + ".exercise_id"] && <p className="notice error" role="alert">{errors[path + ".exercise_id"]}</p>}
    <ol className="set-list">
      {entry.sets.map((row, j) => {
        const prefix = path + ".sets." + j;
        const number = row.set_number ?? j + 1;
        return <li className="set-row" key={row.key}>
          <span className="set-label">Подход {number}</span>
          <FormField label="Повторения" aria-label={"Повторения, подход " + number}
            name={prefix + ".repetitions"} inputMode="numeric" autoComplete="off"
            value={row.repetitions} error={errors[prefix + ".repetitions"]}
            onChange={event => onChange(j, "repetitions", event.target.value)} />
          <FormField label="Вес, кг" aria-label={"Вес, кг, подход " + number}
            name={prefix + ".weight"} inputMode="decimal" autoComplete="off"
            value={row.weight} error={errors[prefix + ".weight"]}
            onChange={event => onChange(j, "weight", event.target.value)} />
          {entry.sets.length > 1 && <button type="button" className="secondary remove-set"
            aria-label={"Убрать подход " + number} onClick={() => onRemoveSet(j)}>Убрать</button>}
        </li>;
      })}
    </ol>
    {errors[path + ".sets"] && <p className="notice error" role="alert">{errors[path + ".sets"]}</p>}
    <button type="button" className="secondary" name={path + ".sets"} onClick={onAddSet}>+ Подход</button>
  </section>;
}
