import { useLayoutEffect, useRef, useState } from "react";
import { Link, useNavigate, useOutletContext } from "react-router-dom";
import { isAwardList } from "../api/socialApi.js";
import { saveWorkout, updateWorkout } from "../api/workoutsApi.js";
import { isRecordList } from "../api/statisticsApi.js";
import { useSession } from "../app/SessionProvider.jsx";
import ExercisePicker from "./ExercisePicker.jsx";
import FormField from "./FormField.jsx";
import VerifyWorkoutSave, { VerifyWorkoutEdit } from "./VerifyWorkoutSave.jsx";
import WorkoutExerciseFields from "./WorkoutExerciseFields.jsx";
import { emptyWorkout, makeWorkoutDraft, toWorkoutPatch, toWorkoutPayload } from "./workoutDraft.js";

export { toWorkoutPayload } from "./workoutDraft.js";

export default function WorkoutForm({ workout = null, historySearch = "" }) {
  const editing = import.meta.env.GYMTRACKER_WORKOUT_EDIT && Boolean(workout);
  const details = editing ? "/app/workouts/" + workout.id : "/app";
  const [initial] = useState(() => editing ? makeWorkoutDraft(workout) : emptyWorkout());
  const [draft, setDraft] = useState(initial);
  const [errors, setErrors] = useState({});
  const [problem, setProblem] = useState("");
  const [unconfirmed, setUnconfirmed] = useState(null);
  const [picker, setPicker] = useState(false);
  const [busy, setBusy] = useState(false);
  const serial = useRef(0);
  const pending = useRef(false);
  const form = useRef(null);
  const navigate = useNavigate();
  const { user, withSession } = useSession();
  const { setDirty, setSaving, workoutReceipt } = useOutletContext();
  const dirty = JSON.stringify(draft) !== JSON.stringify(initial);
  const firstError = Object.keys(errors)[0];

  useLayoutEffect(() => { setDirty(dirty); setSaving(busy); }, [dirty, busy, setDirty, setSaving]);
  useLayoutEffect(() => () => { setDirty(false); setSaving(false); }, [setDirty, setSaving]);

  function change(next) {
    setDraft(next); setErrors({}); setProblem("");
  }
  function replaceSets(index, sets) {
    if (sets.length !== draft.exercises[index].sets.length) {
      sets = sets.map((row, i) => ({ ...row, set_number: i + 1 }));
    }
    change({ ...draft, exercises: draft.exercises.map((item, i) => i === index ? { ...item, sets } : item) });
  }
  function replaceExercises(exercises) {
    change({ ...draft, exercises: exercises.map((entry, i) => ({ ...entry, position: i + 1 })) });
  }
  function newSet() {
    return { key: ++serial.current, repetitions: "", weight: "" };
  }
  function addExercise(item) {
    const entry = { key: ++serial.current, exercise_id: item.id, name: item.name, sets: [newSet()] };
    replaceExercises([...draft.exercises, entry]);
    setPicker(false);
  }
  function focusField(path) {
    form.current?.elements.namedItem(path)?.focus();
  }
  function showErrors(next) {
    setErrors(next);
    requestAnimationFrame(() => focusField(Object.keys(next)[0]));
  }
  function finishEdit() {
    setDraft(initial); setDirty(false); setSaving(false);
    navigate(details, { replace: true, state: { updatedId: workout.id, historySearch } });
  }
  async function save(event) {
    event.preventDefault();
    if (pending.current || unconfirmed) return;
    const { payload, errors: invalid } = editing ? toWorkoutPatch(draft, initial) : toWorkoutPayload(draft);
    if (Object.keys(invalid).length) { showErrors(invalid); return; }
    if (editing && !Object.keys(payload).length) {
      setProblem("Данные тренировки совпадают с сохранёнными.");
      return;
    }
    pending.current = true;
    setBusy(true); setProblem(""); setErrors({});
    try {
      if (editing) {
        await withSession(token => updateWorkout(workout.id, payload, token));
        finishEdit();
        return;
      }
      const saved = await withSession(token => saveWorkout(payload, token));
      if (import.meta.env.GYMTRACKER_RECORDS || import.meta.env.GYMTRACKER_ACHIEVEMENTS) {
        workoutReceipt.current = {
          ownerId: user.id, workoutId: saved.id,
          records: import.meta.env.GYMTRACKER_RECORDS && isRecordList(saved.new_records) ? saved.new_records : [],
          achievements: import.meta.env.GYMTRACKER_ACHIEVEMENTS && isAwardList(saved.new_achievements) ? saved.new_achievements : [],
        };
      }
      setDraft(initial); setDirty(false); setSaving(false);
      navigate("/app/workouts", { replace: true, state: { savedId: saved.id } });
    } catch (error) {
      const field = error.details?.field;
      if (field && form.current?.elements.namedItem(field)) {
        const message = error.status === 404 ? "Упражнение недоступно. Удалите его и выберите другое." : error.message;
        showErrors({ [field]: message });
      } else if (error.status === 0 || error.code === "INVALID_RESPONSE"
                 || (error.status >= 500 && error.code !== "DATABASE_ERROR")) {
        setUnconfirmed(payload);
      } else {
        setProblem(error.message);
      }
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  return <section className="panel workout-editor">
    <form ref={form} onSubmit={save} noValidate aria-busy={busy}>
      <fieldset disabled={busy || (editing && Boolean(unconfirmed))}>
        <div className="workout-meta">
          <FormField type="date" name="date" label="Дата тренировки" required value={draft.date}
            error={errors.date} onChange={event => change({ ...draft, date: event.target.value })} />
          <FormField name="comment" label="Комментарий" placeholder="Необязательно" value={draft.comment} multiline={editing}
            error={errors.comment} onChange={event => change({ ...draft, comment: event.target.value })} />
        </div>
        <h2>Упражнения и подходы</h2>
        {!draft.exercises.length && <p className="empty">Добавьте первое упражнение из справочника.</p>}
        {errors.exercises && <p className="notice error" role="alert">{errors.exercises}</p>}
        {draft.exercises.map((entry, i) => <WorkoutExerciseFields key={entry.key} entry={entry} index={i} errors={errors}
          onChange={(j, field, value) => replaceSets(i, entry.sets.map((row, k) => k === j ? { ...row, [field]: value } : row))}
          onAddSet={() => replaceSets(i, [...entry.sets, newSet()])}
          onRemoveSet={j => replaceSets(i, entry.sets.filter((_, k) => k !== j))}
          onRemove={() => replaceExercises(draft.exercises.filter((_, k) => k !== i))} />)}
        <button type="button" name="exercises" className="secondary add-workout-exercise" onClick={() => setPicker(true)}>+ Упражнение</button>
        {draft.exercises.length > 0 && <p className="muted weight-note">Для двух гантелей указывайте суммарный вес. Без отягощения можно указать 0 кг.</p>}
      </fieldset>
      {firstError && <div className="notice error">Проверьте отмеченные поля. <button type="button"
        className="text-action" onClick={() => focusField(firstError)}>Исправить</button></div>}
      {problem && <p className="notice error" role="alert">{problem}</p>}
      {unconfirmed && (editing
        ? <VerifyWorkoutEdit id={workout.id} patch={unconfirmed} onConfirmed={finishEdit} onAllowRetry={() => setUnconfirmed(null)} />
        : <VerifyWorkoutSave date={unconfirmed.date} onAllowRetry={() => setUnconfirmed(null)} />)}
      <div className="button-row editor-actions">
        <Link className="button secondary" to={details} state={{ historySearch }}>Отмена</Link>
        <button type="submit" disabled={busy || Boolean(unconfirmed) || (editing && !dirty)}>
          {busy ? "Сохраняем…" : "Сохранить тренировку"}
        </button>
      </div>
    </form>
    {picker && <ExercisePicker onChoose={addExercise} onCancel={() => setPicker(false)} />}
  </section>;
}
