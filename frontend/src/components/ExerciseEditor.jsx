import { useLayoutEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { createExercise, matchesExercise, updateExercise } from "../api/adminApi.js";
import { listExercises } from "../api/exercisesApi.js";
import { useSession } from "../app/SessionProvider.jsx";
import FormField from "./FormField.jsx";
import useModalDialog from "./useModalDialog.js";

function exerciseFields(draft, exercise) {
  const fields = {
    name: draft.name.trim(),
    description: draft.description.trim() ? draft.description : null,
    load_type: draft.load_type,
  };
  if (!exercise) return fields;
  return Object.fromEntries(Object.entries(fields).filter(([key, value]) =>
    draft[key] !== (exercise[key] ?? "") && value !== exercise[key]));
}

export default function ExerciseEditor({ exercise, catalogue, onClose, onSaved }) {
  const dialog = useModalDialog();
  const { withSession, refresh } = useSession();
  const { setSaving, setDirty } = useOutletContext();
  const [draft, setDraft] = useState({
    name: exercise?.name ?? "",
    description: exercise?.description ?? "",
    load_type: exercise?.load_type ?? "external",
  });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(false);
  const pending = useRef(false);
  const fields = exerciseFields(draft, exercise);
  const changed = exercise ? Object.keys(fields).length > 0 :
    Boolean(draft.name || draft.description || draft.load_type !== "external");

  useLayoutEffect(() => { setDirty(changed); setSaving(busy); }, [changed, busy, setDirty, setSaving]);
  useLayoutEffect(() => () => { setDirty(false); setSaving(false); }, [setDirty, setSaving]);
  useLayoutEffect(() => {
    if (!busy && error?.field) dialog.current?.querySelector("form").elements.namedItem(error.field)?.focus();
  }, [busy, error, dialog]);

  function edit(event) {
    const { name, value } = event.target;
    setDraft(previous => ({ ...previous, [name]: value }));
    setError(null);
  }

  function showError(message, field) {
    setError({ message, field });
  }

  async function verifySave() {
    // A missing receipt must never trigger a second POST. Only consider newly visible ids for a create.
    setChecking(true);
    try {
      const { items } = await withSession(() => listExercises());
      const originalIds = new Set(catalogue.map(row => row.id));
      const saved = items.find(row => (exercise ? row.id === exercise.id : !originalIds.has(row.id)) &&
        matchesExercise(row, fields));
      if (saved) {
        onSaved(saved);
      } else {
        setChecking(false);
        showError("Изменения не найдены в справочнике. Проверьте поля и повторите сохранение.");
      }
    } catch {
      showError("Не удалось проверить сохранение. Восстановите соединение и проверьте справочник.");
    }
  }

  async function save(event) {
    event.preventDefault();
    if (pending.current || (exercise && !changed)) return;
    if (!draft.name.trim()) return showError("Введите название упражнения.", "name");
    if (Array.from(draft.name.trim()).length > 160) return showError("Допустимо до 160 символов.", "name");
    pending.current = true;
    setBusy(true);
    setError(null);
    try {
      if (checking) return await verifySave();
      const saved = await withSession(token => exercise
        ? updateExercise(exercise.id, fields, token)
        : createExercise(fields, token));
      onSaved(saved);
    } catch (problem) {
      if (problem.code === "FORBIDDEN") {
        refresh();
      } else if (problem.code === "NETWORK_ERROR" || problem.code === "INVALID_RESPONSE" || problem.status >= 500) {
        await verifySave();
      } else {
        showError(problem.message, problem.details?.field);
      }
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  function fieldError(name) {
    return error?.field === name ? error.message : undefined;
  }

  return <dialog className="exercise-editor" ref={dialog} aria-labelledby="exercise-editor-title"
    onCancel={event => { event.preventDefault(); if (!busy) onClose(); }}>
    <h2 id="exercise-editor-title">{exercise ? "Изменить упражнение" : "Добавить упражнение"}</h2>
    <form onSubmit={save} noValidate aria-busy={busy}>
      <fieldset disabled={busy || checking}>
        <FormField name="name" label="Название" value={draft.name} onChange={edit} autoFocus required
          error={fieldError("name")} />
        <FormField name="description" label="Описание" multiline rows={3} value={draft.description}
          onChange={edit} error={fieldError("description")} placeholder="Необязательно" />
        <div className="field">
          <label htmlFor="exercise-load">Тип нагрузки</label>
          <select id="exercise-load" name="load_type" required value={draft.load_type} onChange={edit}
            aria-invalid={Boolean(fieldError("load_type"))}>
            <option value="external">Внешний вес</option>
            <option value="bodyweight">Собственный вес</option>
          </select>
          {fieldError("load_type") && <small className="field-error" role="alert">{error.message}</small>}
          {exercise && draft.load_type !== exercise.load_type &&
            <small>Новый тип повлияет на расчёт объёма и рекордов за прошлые тренировки.</small>}
        </div>
      </fieldset>
      {error && !Object.hasOwn(draft, error.field) && <p className="notice error" role="alert">{error.message}</p>}
      <div className="button-row dialog-actions">
        <button type="button" className="secondary" onClick={onClose} disabled={busy}>Отмена</button>
        <button type="submit" disabled={busy || (exercise && !changed)}>
          {checking ? "Проверить сохранение" : busy ? "Сохраняем…" : "Сохранить"}
        </button>
      </div>
    </form>
  </dialog>;
}
