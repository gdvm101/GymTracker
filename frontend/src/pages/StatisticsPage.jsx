import { useCallback, useState } from "react";
import { listExercises } from "../api/exercisesApi.js";
import { getProgress, getSummary } from "../api/statisticsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatCalendarDate } from "../app/calendar.js";
import { formatWeight } from "../app/weight.js";
import ReadStatus from "../components/ReadStatus.jsx";

export { acceptReadResponse as acceptProgressResponse } from "../api/useApiRead.js";

function ExerciseProgress({ exerciseId }) {
  const load = useCallback(signal => getProgress(exerciseId, signal), [exerciseId]);
  const result = useApiRead(load);
  if (result.status !== "ready") return <ReadStatus result={result} />;
  const { points } = result.data;
  if (!points.length) return <p className="empty" role="status">Для этого упражнения пока нет подходов с выполненными повторениями.</p>;
  return <div className="table-wrap"><table className="progress-table" aria-label="Максимальный рабочий вес по тренировкам">
    <thead><tr><th scope="col">Дата</th><th scope="col">Максимальный вес, кг</th></tr></thead>
    <tbody>{points.map(point => <tr key={point.workout_id}>
      <td><time dateTime={point.date}>{formatCalendarDate(point.date)}</time></td>
      <td>{formatWeight(point.value)}</td>
    </tr>)}</tbody>
  </table></div>;
}

export default function StatisticsPage() {
  const summary = useApiRead(getSummary);
  const catalog = useApiRead(listExercises);
  const [exerciseId, selectExercise] = useState("");
  return <>
    <div className="section-title"><h1>Статистика прогресса</h1></div>
    <div className="stats-layout">
      <section className="metric stats-summary" aria-labelledby="stats-count">
        <h2 id="stats-count">Всего тренировок</h2>
        <ReadStatus result={summary} />
        {summary.status === "ready" && <><strong>{summary.data.workout_count}</strong><small>За всё время</small></>}
      </section>
      <section className="panel stats-progress" aria-labelledby="stats-progress">
        <h2 id="stats-progress">Изменение рабочего веса</h2>
        <p className="muted">Для каждой тренировки показан самый большой вес, с которым выполнено хотя бы одно повторение.</p>
        <ReadStatus result={catalog} />
        {catalog.status === "ready" && (catalog.data.items.length ? <>
          <div className="field stats-choice"><label htmlFor="stats-exercise">Упражнение</label>
            <select id="stats-exercise" value={exerciseId} onChange={event => selectExercise(event.target.value)}>
              <option value="">Выберите упражнение</option>
              {catalog.data.items.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </div>
          {exerciseId && <ExerciseProgress exerciseId={exerciseId} />}
        </> : <p className="empty">В справочнике пока нет упражнений.</p>)}
      </section>
    </div>
  </>;
}
