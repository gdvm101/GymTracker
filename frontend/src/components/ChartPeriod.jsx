import { useState } from "react";
import { measurementToday } from "../app/calendar.js";
import FormField from "./FormField.jsx";
import { allTime, describePeriod, lastDays, periodChoice, periodError } from "./chartPeriod.js";

export default function ChartPeriod({ label, period, onApply, weekly = false, children }) {
  const defaultChoice = weekly ? "week" : "all";
  const today = weekly ? new Date(measurementToday() + "T12:00:00") : new Date();
  const [choice, setChoice] = useState(() => !period.date_from && !period.date_to
    ? defaultChoice : periodChoice(period, today));
  const [draft, setDraft] = useState(period);
  const [errors, setErrors] = useState({});

  function choose(event) {
    const value = event.target.value;
    setChoice(value);
    setErrors({});
    if (value === "custom") setDraft(period);
    else onApply(value === defaultChoice ? allTime : lastDays(Number(value), today));
  }

  function edit(event) {
    setDraft({ ...draft, [event.target.name]: event.target.value });
    setErrors({});
  }

  function apply(event) {
    event.preventDefault();
    const nextErrors = periodError(draft);
    setErrors(nextErrors);
    if (!Object.keys(nextErrors).length) onApply(draft);
  }

  return <form className="chart-period" aria-label="Выбор периода" onSubmit={apply}>
    <div className="period-controls">
      <div className="field"><label htmlFor="chart-period">{label}</label>
        <select id="chart-period" value={choice} onChange={choose}>
          <option value={defaultChoice}>{weekly ? "Текущая неделя" : "За всё время"}</option>
          <option value="7">Последние 7 дней</option>
          <option value="30">Последние 30 дней</option>
          <option value="custom">Свой период</option>
        </select>
      </div>
      {children}
    </div>
    {choice === "custom" && <div className="chart-dates">
      <FormField label="Дата начала" name="date_from" type="date" value={draft.date_from} onChange={edit} error={errors.date_from} />
      <FormField label="Дата окончания" name="date_to" type="date" value={draft.date_to} onChange={edit} error={errors.date_to} />
      <button type="submit" className="secondary">Применить</button>
    </div>}
    <p id="chart-range" className="chart-range" aria-live="polite" hidden={choice === defaultChoice}>
      {weekly && !period.date_from && !period.date_to ? "Текущая неделя" : describePeriod(period)}
    </p>
  </form>;
}
