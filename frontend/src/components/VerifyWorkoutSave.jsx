import { useCallback } from "react";
import { getWorkout, listWorkouts } from "../api/workoutsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatCalendarDate } from "../app/calendar.js";
import ReadStatus from "./ReadStatus.jsx";
import { makeWorkoutDraft, toWorkoutPayload } from "./workoutDraft.js";

export function VerifyWorkoutEdit({ id, patch, onConfirmed, onAllowRetry }) {
  const load = useCallback(signal => getWorkout(id, signal), [id]);
  const result = useApiRead(load);
  const current = result.data?.id === id && toWorkoutPayload(makeWorkoutDraft(result.data)).payload;
  const matches = current && Object.keys(patch).every(key =>
    JSON.stringify(current[key]) === JSON.stringify(patch[key]));
  return <section className="verification" aria-label="Проверка изменений">
    <h2>Проверка изменений</h2>
    <ReadStatus result={result} />
    {result.status === "ready" && (matches ? <>
      <p role="status">Изменения уже сохранены.</p>
      <button type="button" onClick={onConfirmed}>Открыть тренировку</button>
    </> : <>
      <p>Данные в истории отличаются от черновика. Сверьте их перед повторной отправкой.</p>
      <div className="button-row">
        <a href={"/app/workouts/" + id} target="_blank" rel="noreferrer">Посмотреть запись</a>
        <button type="button" className="secondary" onClick={result.retry}>Проверить ещё раз</button>
        <button type="button" onClick={onAllowRetry}>Продолжить редактирование</button>
      </div>
    </>)}
  </section>;
}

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
