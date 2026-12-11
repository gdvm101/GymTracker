import FormField from "./FormField.jsx";

export default function ProgramEntryRow({ row, index, total, errors, onField, onMove, onRemove }) {
  return <li className="plan-row">
    <div className="plan-exercise">
      <span className="entry-number" aria-label={"Позиция " + row.position}>{row.position}</span>
      <strong>{row.name}</strong>
    </div>
    {[["planned_sets", "Подходы"], ["planned_reps", "Повторения"]].map(([field, label]) => {
      const path = "exercises." + index + "." + field;
      return <FormField key={field} name={path} label={label} aria-label={label + ", строка " + (index + 1)}
        inputMode="numeric" autoComplete="off" value={row[field]} error={errors[path]}
        onChange={event => onField(field, event.target.value)} />;
    })}
    <div className="row-actions">
      <button type="button" className="secondary move" disabled={index === 0} onClick={() => onMove(-1)}
        aria-label={"Поднять строку " + (index + 1)} title="Поднять строку">↑</button>
      <button type="button" className="secondary move" disabled={index === total - 1} onClick={() => onMove(1)}
        aria-label={"Опустить строку " + (index + 1)} title="Опустить строку">↓</button>
      <button type="button" className="secondary remove" onClick={onRemove}
        aria-label={"Удалить строку " + (index + 1)}>Удалить строку</button>
    </div>
  </li>;
}
