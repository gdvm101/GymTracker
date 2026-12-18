import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useOutletContext } from "react-router-dom";
import { listExercises } from "../api/exercisesApi.js";
import ChartPeriod from "../components/ChartPeriod.jsx";
import { allTime } from "../components/chartPeriod.js";
import { listWorkouts } from "../api/workoutsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatCalendarDate } from "../app/calendar.js";
import { useSession } from "../app/SessionProvider.jsx";
import { formatWeight } from "../app/weight.js";
import ReadStatus from "../components/ReadStatus.jsx";

function HistoryFilters({ period, exerciseId, onChange }) {
  const catalog = useApiRead(listExercises);
  return <section className="panel history-filters" aria-label="Фильтры истории">
    <ChartPeriod label="Период" period={period} onApply={value => onChange(value, exerciseId)} />
    <ReadStatus result={catalog} />
    {catalog.status === "ready" && <div className="field">
      <label htmlFor="history-exercise">Упражнение</label>
      <select id="history-exercise" value={exerciseId} onChange={event => onChange(period, event.target.value)}>
        <option value="">Все упражнения</option>
        {catalog.data.items.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
    </div>}
  </section>;
}

export default function WorkoutHistoryPage() {
  const { state } = useLocation();
  const navigate = useNavigate();
  const { user } = useSession();
  const { workoutReceipt } = useOutletContext();
  const [receipt] = useState(() => workoutReceipt.current);
  const confirmation = receipt && receipt.ownerId === user.id && receipt.workoutId === state?.savedId ? receipt : null;
  const records = confirmation?.records ?? [];
  const achievements = confirmation?.achievements ?? [];
  useEffect(() => { workoutReceipt.current = null; }, [workoutReceipt]);
  const [selectedId, select] = useState(state?.savedId ?? state?.selectedId ?? null);
  const [period, setPeriod] = useState(allTime);
  const [exerciseId, setExerciseId] = useState("");
  const filtered = Boolean(period.date_from || period.date_to || exerciseId);
  const load = useCallback(signal => listWorkouts(signal, { ...period, exercise_id: exerciseId }), [period, exerciseId]);
  const history = useApiRead(load);

  function filterHistory(nextPeriod, nextExercise) {
    select(null);
    setPeriod(nextPeriod);
    setExerciseId(nextExercise);
  }

  const items = history.data?.items ?? [];
  const showSaved = items.some(row => row.id === state?.savedId);
  const selected = items.find(row => row.id === selectedId);
  return <>
    <div className="section-title page-heading"><h1>История тренировок</h1>
      <Link className="button" to="/app/workouts/new">Начать тренировку</Link>
    </div>
    {showSaved && <div className="notice workout-feedback" role="status">
      <p>Тренировка сохранена.</p>
      {import.meta.env.GYMTRACKER_RECORDS && records.length > 0 && <>
        <strong>{records.length === 1 ? "Новый личный рекорд" : "Новые личные рекорды"}</strong>
        <ul>{records.map(record => <li key={record.exercise_id}>
          {record.exercise_name} — {formatWeight(record.max_weight)} кг
        </li>)}</ul>
      </>}
      {import.meta.env.GYMTRACKER_ACHIEVEMENTS && achievements.length > 0 && <>
        <strong>{achievements.length === 1 ? "Новое достижение" : "Новые достижения"}</strong>
        <ul>{achievements.map(award => <li key={award.code}>{award.title}</li>)}</ul>
      </>}
    </div>}
    {state?.deletionMessage && <p className="notice" role="status">{state.deletionMessage}</p>}
    {import.meta.env.GYMTRACKER_HISTORY_FILTERS &&
      <HistoryFilters period={period} exerciseId={exerciseId} onChange={filterHistory} />}
    <section className="panel">
      <h2>Сохранённые тренировки</h2>
      <ReadStatus result={history} />
      {history.status === "ready" && (items.length ? <>
        <div className="table-wrap"><table className="history-table" aria-label="Сохранённые тренировки">
          <thead><tr><th>Дата</th><th>Комментарий</th><th>Упражнений</th><th>Подходов</th></tr></thead>
          <tbody>{items.map(row => {
            const date = formatCalendarDate(row.date);
            return <tr key={row.id} data-selected={row.id === selectedId} onClick={() => select(row.id)}>
              <td><label className="radio-name"><input type="radio" name="selected-workout" checked={row.id === selectedId}
                aria-label={"Тренировка " + date + (row.comment ? ", " + row.comment : "")}
                onChange={() => select(row.id)} /><time dateTime={row.date}>{date}</time></label></td>
              <td className="history-comment">{row.comment || "Без комментария"}</td>
              <td><span className="mobile-label">Упражнений </span>{row.exercise_count}</td>
              <td><span className="mobile-label">Подходов </span>{row.set_count}</td>
            </tr>;
          })}</tbody>
        </table></div>
        <div className="button-row list-actions">
          <button type="button" disabled={!selected} onClick={() => navigate("/app/workouts/" + selected.id)}>Открыть тренировку</button>
        </div>
      </> : <div className="empty"><p>{filtered
        ? "По этим условиям тренировок нет. Выберите «За всё время» и «Все упражнения»."
        : "Тренировок пока нет. Запишите первое занятие, и здесь появятся его дата и подходы."}</p></div>)}
    </section>
  </>;
}
