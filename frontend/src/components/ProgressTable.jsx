import { formatCalendarDate } from "../app/calendar.js";
import { formatWeight } from "../app/weight.js";

export default function ProgressTable({ points, label, showWorkout = false }) {
  return <div className="table-wrap"><table className="progress-table" aria-label={label}>
    <thead><tr>
      <th scope="col">Дата</th>
      {showWorkout && <th scope="col">Тренировка</th>}
      <th scope="col">Максимальный вес, кг</th>
    </tr></thead>
    <tbody>{points.map(point => <tr key={point.workout_id}>
      <td><time dateTime={point.date}>{formatCalendarDate(point.date)}</time></td>
      {showWorkout && <td>№ {point.workout_id}</td>}
      <td>{formatWeight(point.value)}</td>
    </tr>)}</tbody>
  </table></div>;
}
