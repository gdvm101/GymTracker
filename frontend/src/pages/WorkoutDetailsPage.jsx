import { useCallback, useState } from "react";
import { Link, Navigate, useLocation, useNavigate, useParams } from "react-router-dom";
import { getWorkout } from "../api/workoutsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatCalendarDate } from "../app/calendar.js";
import { formatWeight } from "../app/weight.js";
import DeleteWorkoutButton from "../components/DeleteWorkoutButton.jsx";
import ReadStatus from "../components/ReadStatus.jsx";
import WorkoutForm from "../components/WorkoutForm.jsx";

function WorkoutDetails({ id, edit }) {
  const { state } = useLocation();
  const historySearch = import.meta.env.GYMTRACKER_HISTORY_FILTERS ? state?.historySearch ?? "" : "";
  const historyPath = "/app/workouts" + historySearch;
  const navigate = useNavigate();
  const [checkingRemoval, setCheckingRemoval] = useState(false);
  const load = useCallback(signal => getWorkout(id, signal), [id]);
  const result = useApiRead(load);

  function refreshAfterDelete(workout, confirmed) {
    if (confirmed) {
      navigate(historyPath, { replace: true, state: { deletedId: workout.id } });
      return;
    }
    setCheckingRemoval(true);
    result.retry();
  }

  if (checkingRemoval && result.error?.status === 404) {
    return <Navigate to={historyPath} replace state={{ missingId: id }} />;
  }
  if (result.status !== "ready") return <div className="panel">
    {result.error?.status === 404 || result.error?.status === 422
      ? <p role="alert">Запись не найдена.</p> : <ReadStatus result={result} />}
    <Link to={historyPath} state={{ selectedId: state?.updatedId ?? state?.selectedId }}>Вернуться к истории</Link>
  </div>;
  const workout = result.data;
  if (import.meta.env.GYMTRACKER_WORKOUT_EDIT && edit) return <>
    <div className="section-title"><h1>Редактирование тренировки</h1></div>
    <WorkoutForm workout={workout} historySearch={historySearch} />
  </>;
  return <>
    <div className="section-title">
      <div className="page-heading">
        <h1>Тренировка <time dateTime={workout.date}>{formatCalendarDate(workout.date)}</time></h1>
        {(import.meta.env.GYMTRACKER_WORKOUT_EDIT || import.meta.env.GYMTRACKER_WORKOUT_DELETE) &&
          <div className="button-row">
            {import.meta.env.GYMTRACKER_WORKOUT_EDIT &&
              <Link className="button" to={"/app/workouts/" + workout.id + "/edit"}
                state={{ historySearch }}>Редактировать</Link>}
            {import.meta.env.GYMTRACKER_WORKOUT_DELETE && <DeleteWorkoutButton item={workout} onRefresh={refreshAfterDelete} />}
          </div>}
      </div>
      {workout.comment && <p className="session-comment">{workout.comment}</p>}
    </div>
    {checkingRemoval
      ? <p className="notice error" role="alert">Тренировка осталась в истории. Можно повторить удаление.</p>
      : state?.updatedId === workout.id && <p className="notice" role="status">Изменения сохранены.</p>}
    {workout.exercises.map(entry => <section className="panel workout-detail" key={entry.id}>
      <h2>{entry.exercise_name}</h2>
      {entry.sets.length ? <div className="table-wrap">
        <table aria-label={"Подходы — " + entry.exercise_name}>
          <thead><tr><th>Подход</th><th>Повторения</th><th>Вес, кг</th></tr></thead>
          <tbody>{entry.sets.map(row => <tr key={row.id}>
            <td>{row.set_number}</td><td>{row.repetitions}</td><td>{formatWeight(row.weight)}</td>
          </tr>)}</tbody>
        </table>
      </div> : <p className="empty">Подходы не записаны.</p>}
    </section>)}
    {!workout.exercises.length && <p className="empty">В этой записи нет упражнений.</p>}
    <Link className="button secondary" to={historyPath} state={{ selectedId: workout.id }}>Вернуться к истории</Link>
  </>;
}

export default function WorkoutDetailsPage({ edit = false }) {
  const { id } = useParams();
  return <WorkoutDetails key={edit ? id + "/edit" : id} id={id} edit={edit} />;
}
