import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useSession } from "../app/SessionProvider.jsx";
import { listPrograms } from "../api/programsApi.js";
import { listWorkouts } from "../api/workoutsApi.js";
import { getSummary } from "../api/statisticsApi.js";

const formatDate = iso => new Intl.DateTimeFormat("ru-RU", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" })
  .format(new Date(iso + "T00:00:00Z"));

export default function DashboardPage() {
  const { withSession } = useSession();
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState({ state: "loading" });
  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    async function load() {
      try {
        const [summary, workouts, programs] = await withSession(() =>
          Promise.all([getSummary(signal), listWorkouts(signal), listPrograms(signal)]));
        if (!signal.aborted) setResult({ state: "ready", summary, workouts: workouts.items, programs });
      } catch (error) {
        if (!signal.aborted) setResult({ state: "error", message: error.message });
      }
    }
    load();
    return () => controller.abort();
  }, [withSession, attempt]);

  function retry() { setResult({ state: "loading" }); setAttempt(value => value + 1); }
  return <>
    <div className="section-title"><h1>Главная</h1><p>Обзор вашей тренировочной активности</p></div>
    {result.state === "loading" && <p role="status">Загружаем данные дневника…</p>}
    {result.state === "error" && <div className="panel">
      <p role="alert">{result.message}</p><button onClick={retry}>Повторить</button>
    </div>}
    {result.state === "ready" && <>
      <div className="metric-grid">
        <div className="metric"><h2>Всего тренировок</h2><strong>{result.summary.workout_count}</strong><small>За всё время</small></div>
        <div className="metric"><h2>Последняя тренировка</h2>{result.workouts[0]
          ? <><strong className="metric-text">{formatDate(result.workouts[0].date)}</strong><small>{result.workouts[0].comment}</small></>
          : <strong className="metric-text">Тренировок пока нет</strong>}</div>
        <div className="metric"><h2>Упражнений в программах</h2>
          <strong>{result.programs.reduce((sum, program) => sum + program.exercise_count, 0)}</strong>
          <small>Программ в дневнике · {result.programs.length}</small>
        </div>
      </div>
      <div className="overview-grid">
        <section className="panel recent"><h2>Последние тренировки</h2>
          {result.workouts.length ? <div className="table-wrap"><table>
            <thead><tr><th>Дата</th><th>Комментарий</th><th>Упражнений</th></tr></thead>
            <tbody>{result.workouts.slice(0, 3).map(row => <tr key={row.id}>
              <td>{formatDate(row.date)}</td><td>{row.comment || "—"}</td><td>{row.exercise_count}</td>
            </tr>)}</tbody>
          </table></div> : <p className="empty">Здесь появятся ваши сохранённые занятия.</p>}
          <Link className="history-link" to="/app/workouts">Открыть историю</Link>
        </section>
        <section className="panel quick"><h2>Быстрые действия</h2>
          <div className="quick-links">
            <Link className="button" to="/app/workouts/new">Начать тренировку</Link>
            <Link to="/app/programs/new">Создать программу</Link>
            <Link to="/app/stats">Открыть статистику</Link>
            <Link to="/app/programs">Мои программы</Link>
            <Link to="/app/profile">Открыть профиль</Link>
          </div>
        </section>
      </div>
    </>}
  </>;
}
