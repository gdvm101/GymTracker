import { useRef, useState } from "react";
import { useNavigate, useOutletContext } from "react-router-dom";
import { deleteWorkout } from "../api/workoutsApi.js";
import { formatCalendarDate } from "../app/calendar.js";
import { useSession } from "../app/SessionProvider.jsx";
import ConfirmDialog from "./ConfirmDialog.jsx";

export default function DeleteWorkoutButton({ workout }) {
  const { withSession } = useSession();
  const { setSaving } = useOutletContext();
  const navigate = useNavigate();
  const pending = useRef(false);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function remove() {
    if (pending.current) return;
    pending.current = true;
    setAsking(false);
    setBusy(true);
    setSaving(true);
    let deletionMessage = "Тренировка удалена.";
    try {
      await withSession(token => deleteWorkout(workout.id, token));
    } catch (error) {
      if (error.status === 404) deletionMessage = "Запись уже отсутствует в истории.";
      else if (error.status === 0 || error.status >= 500 || error.code === "INVALID_RESPONSE") {
        deletionMessage = "Удаление не подтверждено. Проверьте список тренировок.";
      } else {
        setProblem(error.message);
        return;
      }
    } finally {
      pending.current = false;
      setSaving(false);
      setBusy(false);
    }
    navigate("/app/workouts", { replace: true, state: { deletionMessage } });
  }

  return <>
    <button type="button" className="secondary" disabled={busy}
      onClick={() => { setProblem(""); setAsking(true); }}>{busy ? "Удаляем…" : "Удалить"}</button>
    {problem && <p className="notice error" role="alert">{problem}</p>}
    {asking && <ConfirmDialog title="Удалить тренировку?"
      message={<>Тренировка за {formatCalendarDate(workout.date)} и все её подходы будут удалены.</>}
      cancelLabel="Отмена" acceptLabel="Удалить" onCancel={() => setAsking(false)} onAccept={remove} />}
  </>;
}
