import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate, useOutletContext } from "react-router-dom";
import { listExercises } from "../api/exercisesApi.js";
import { historyQuery, listWorkouts } from "../api/workoutsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatCalendarDate } from "../app/calendar.js";
import { useSession } from "../app/SessionProvider.jsx";
import { formatWeight } from "../app/weight.js";
import ChartPeriod from "../components/ChartPeriod.jsx";
import ReadStatus from "../components/ReadStatus.jsx";

const filtersEnabled = import.meta.env.GYMTRACKER_HISTORY_FILTERS;

function readFilters(search) {
  const params = new URLSearchParams(search);
  return {
    date_from: params.get("date_from") || "",
    date_to: params.get("date_to") || "",
    exercise_id: params.get("exercise_id") || "",
  };
}

function HistoryFilters({ filters, onApply }) {
  const catalog = useApiRead(listExercises);
  const exercises = catalog.data?.items ?? [];
  const { date_from, date_to, exercise_id } = filters;
  const missing = exercise_id && !exercises.some(item => String(item.id) === exercise_id);
  return <section className="panel history-filters" aria-label="Фильтры истории">
    <ChartPeriod key={date_from + "/" + date_to} label="Период" period={{ date_from, date_to }}
      onApply={period => onApply({ ...period, exercise_id })}>
      <div className="field">
        <label htmlFor="history-exercise">Упражнение</label>
        <select id="history-exercise" value={exercise_id} disabled={!exercises.length && !exercise_id}
          onChange={event => onApply({ ...filters, exercise_id: event.target.value })}>
          <option value="">Все упражнения</option>
          {missing && <option value={exercise_id} disabled>
            {catalog.status === "loading" ? "Загружаем…" : "Упражнение недоступно"}
          </option>}
          {exercises.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </div>
      <button type="button" className="secondary" disabled={!date_from && !date_to && !exercise_id}
        onClick={() => onApply({})}>Сбросить фильтры</button>
    </ChartPeriod>
    <ReadStatus result={catalog} />
    {catalog.status === "ready" && !exercises.length && <p className="empty">В справочнике пока нет упражнений.</p>}
  </section>;
}

export default function WorkoutHistoryPage() {
  const { state, search } = useLocation();
  const navigate = useNavigate();
  const { user } = useSession();
  const { workoutReceipt } = useOutletContext();
  const [receipt] = useState(() => workoutReceipt.current);
  const confirmation = receipt && receipt.ownerId === user.id && receipt.workoutId === state?.savedId ? receipt : null;
  const records = confirmation?.records ?? [];
  const achievements = confirmation?.achievements ?? [];
  useEffect(() => { workoutReceipt.current = null; }, [workoutReceipt]);
  const [selectedId, select] = useState(state?.savedId ?? state?.selectedId ?? null);
  const filters = useMemo(() => filtersEnabled ? readFilters(search) : {}, [search]);
  const historySearch = historyQuery(filters);
  const load = useCallback(signal => listWorkouts(signal, filters), [filters]);
  const history = useApiRead(load);
  const items = history.data?.items ?? [];
  const selected = items.find(row => row.id === selectedId);
  const showSaved = items.some(row => row.id === state?.savedId);

  function applyFilters(next) {
    select(null);
    navigate("/app/workouts" + historyQuery(next));
  }

  function openWorkout() {
    navigate("/app/workouts/" + selected.id, { state: { historySearch, selectedId: selected.id } });
  }

  return <>
    <div className="section-title page-heading"><h1>История тренировок</h1>
      <Link className="button" to="/app/workouts/new">Начать тренировку</Link>
    </div>
    {import.meta.env.GYMTRACKER_WORKOUT_DELETE && history.status === "ready" && (state?.deletedId || state?.missingId) &&
      <p className="notice" role="status">{state.deletedId ? "Тренировка удалена." : "Этой тренировки уже нет в истории."}</p>}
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
    {filtersEnabled && <HistoryFilters filters={filters} onApply={applyFilters} />}
    <section className="panel">
      <h2>Сохранённые тренировки</h2>
      {historySearch && history.error?.status === 404
        ? <p className="notice error" role="alert">Упражнение не найдено. Выберите другое или сбросьте фильтры.</p>
        : historySearch && history.error?.status === 422
          ? <p className="notice error" role="alert">Проверьте период и упражнение или сбросьте фильтры.</p>
          : <ReadStatus result={history} />}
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
          <button type="button" disabled={!selected} onClick={openWorkout}>Открыть тренировку</button>
        </div>
      </> : historySearch
        ? <p className="empty" role="status">По этим фильтрам тренировок нет. Измените условия или сбросьте фильтры.</p>
        : <div className="empty"><p>Тренировок пока нет. Запишите первое занятие, и здесь появятся его дата и подходы.</p></div>)}
    </section>
  </>;
}
