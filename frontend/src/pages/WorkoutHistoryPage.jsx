import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { listWorkouts } from "../api/workoutsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatCalendarDate } from "../app/calendar.js";
import ReadStatus from "../components/ReadStatus.jsx";

export default function WorkoutHistoryPage() {
  const { state } = useLocation();
  const navigate = useNavigate();
  const [selectedId, select] = useState(state?.savedId ?? state?.selectedId ?? null);
  const history = useApiRead(listWorkouts);
  const items = history.data?.items ?? [];
  const selected = items.find(row => row.id === selectedId);
  return <>
    <div className="section-title page-heading"><h1>История тренировок</h1>
      <Link className="button" to="/app/workouts/new">Начать тренировку</Link>
    </div>
    {state?.savedId && <p className="notice" role="status">Тренировка сохранена.</p>}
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
      </> : <div className="empty"><p>Тренировок пока нет. Запишите первое занятие, и здесь появятся его дата и подходы.</p></div>)}
    </section>
  </>;
}
