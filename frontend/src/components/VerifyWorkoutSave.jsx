import { listWorkouts } from "../api/workoutsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatCalendarDate } from "../app/calendar.js";
import ReadStatus from "./ReadStatus.jsx";

export default function VerifyWorkoutSave({ date, onAllowRetry }) {
  const history = useApiRead(listWorkouts);
  const sameDay = (history.data?.items ?? []).filter(row => row.date === date);
  return <section className="verification" aria-label="Проверка сохранения тренировки">
    <h2>Проверьте историю за {formatCalendarDate(date)}</h2>
    <p>Подтверждение не пришло. Сверьте подходы в сохранённых занятиях перед повторной отправкой.</p>
    <ReadStatus result={history} />
    {history.status === "ready" && <>
      {sameDay.length ? <ul>{sameDay.map(row => <li key={row.id}>
        <a href={"/app/workouts/" + row.id} target="_blank" rel="noreferrer">
          {row.comment || "Тренировка " + formatCalendarDate(row.date)}
        </a><span> · упражнений {row.exercise_count} · подходов {row.set_count}</span>
      </li>)}</ul> : <p>За эту дату в истории нет тренировок.</p>}
      <div className="button-row">
        <button type="button" className="secondary" onClick={history.retry}>Обновить историю</button>
        <button type="button" onClick={onAllowRetry}>Записи нет, разрешить повтор</button>
      </div>
    </>}
  </section>;
}
