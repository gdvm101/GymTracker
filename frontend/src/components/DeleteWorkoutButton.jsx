import { deleteWorkout } from "../api/workoutsApi.js";
import { formatCalendarDate } from "../app/calendar.js";
import DeleteButton from "./DeleteButton.jsx";

export default function DeleteWorkoutButton({ item, onRefresh }) {
  return <DeleteButton item={item}
    title="Удалить тренировку?"
    describe={entry => <>Тренировка за <strong>{formatCalendarDate(entry.date)}</strong> и все её подходы
      будут удалены без возможности восстановления.</>}
    remove={deleteWorkout}
    onRefresh={onRefresh}
  />;
}
