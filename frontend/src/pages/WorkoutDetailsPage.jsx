import { useCallback } from "react";
import { Link, useParams } from "react-router-dom";
import { getWorkout } from "../api/workoutsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatCalendarDate } from "../app/calendar.js";
import { formatWeight } from "../app/weight.js";
import DeleteWorkoutButton from "../components/DeleteWorkoutButton.jsx";
import WorkoutForm from "../components/WorkoutForm.jsx";
import ReadStatus from "../components/ReadStatus.jsx";

function WorkoutDetails({ id, edit }) {
  const load = useCallback(signal => getWorkout(id, signal), [id]);
  const result = useApiRead(load);
  if (result.status !== "ready") return <div className="panel">
    {result.error?.status === 404 || result.error?.status === 422
      ? <p role="alert">Запись не найдена.</p> : <ReadStatus result={result} />}
    <Link to="/app/workouts">Вернуться к истории</Link>
  </div>;
  const workout = result.data;
  if (edit) return <>
    <div className="section-title"><h1>Редактирование тренировки</h1></div>
    <WorkoutForm workout={workout} />
  </>;
  return <>
    <div className="section-title">
      <h1>Тренировка <time dateTime={workout.date}>{formatCalendarDate(workout.date)}</time></h1>
      {workout.comment && <p className="session-comment">{workout.comment}</p>}
    </div>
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
    <div className="button-row list-actions">
      <Link className="button secondary" to="/app/workouts" state={{ selectedId: workout.id }}>Вернуться к истории</Link>
      {import.meta.env.GYMTRACKER_WORKOUT_EDIT && <Link className="button" to="edit">Редактировать</Link>}
      {import.meta.env.GYMTRACKER_WORKOUT_DELETE && <DeleteWorkoutButton workout={workout} />}
    </div>
  </>;
}

export default function WorkoutDetailsPage({ edit = false }) {
  const { id } = useParams();
  return <WorkoutDetails key={id + ":" + edit} id={id} edit={edit} />;
}
