import { useLayoutEffect, useRef, useState } from "react";
import { Link, useNavigate, useOutletContext } from "react-router-dom";
import { createProgram, getProgram, updateProgram } from "../api/programsApi.js";
import { useSession } from "../app/SessionProvider.jsx";
import ConfirmDialog from "./ConfirmDialog.jsx";
import ExercisePicker from "./ExercisePicker.jsx";
import FormField from "./FormField.jsx";
import ProgramEntryRow from "./ProgramEntryRow.jsx";
import VerifyCreatedProgram from "./VerifyCreatedProgram.jsx";
import { makeProgramDraft, moveEntry, renumber, toProgramPayload } from "./programDraft.js";

export default function ProgramEditorForm({ program }) {
  const { withSession } = useSession();
  const { setDirty, setSaving } = useOutletContext();
  const navigate = useNavigate();
  const [saved, setSaved] = useState(program);
  const [original, setOriginal] = useState(() => makeProgramDraft(program));
  const [draft, setDraft] = useState(original);
  const [errors, setErrors] = useState({});
  const [problem, setProblem] = useState("");
  const [pickerOpen, setPickerOpen] = useState(false);
  const [conflict, setConflict] = useState(false);
  const [confirmReload, setConfirmReload] = useState(false);
  const [verifyCreate, setVerifyCreate] = useState(false);
  const [busy, setBusy] = useState(false);
  const form = useRef(null);
  const pending = useRef(false);
  const nextKey = useRef(0);
  const dirty = JSON.stringify(original) !== JSON.stringify(draft);

  useLayoutEffect(() => { setDirty(dirty); setSaving(busy); }, [dirty, busy, setDirty, setSaving]);
  useLayoutEffect(() => () => { setDirty(false); setSaving(false); }, [setDirty, setSaving]);

  function edit(next) {
    setErrors({}); setProblem("");
    setDraft(next);
  }
  function updateRows(rows) {
    edit({ ...draft, exercises: rows });
  }
  function choose(item) {
    updateRows(renumber([...draft.exercises, { key: "new-" + (++nextKey.current), exercise_id: item.id,
      name: item.name, planned_sets: "3", planned_reps: "10" }]));
    setPickerOpen(false);
  }
  function showErrors(next) {
    setErrors(next);
    form.current?.elements.namedItem(Object.keys(next)[0])?.focus();
  }
  async function reload() {
    setConfirmReload(false);
    if (pending.current) return;
    pending.current = true;
    setBusy(true); setProblem("");
    try {
      const current = await withSession(() => getProgram(saved.id));
      const fresh = makeProgramDraft(current);
      setSaved(current); setOriginal(fresh); setDraft(fresh);
      setConflict(false); setErrors({});
    } catch (error) {
      setProblem(error.message);
    } finally {
      pending.current = false; setBusy(false);
    }
  }
  async function save(event) {
    event.preventDefault();
    if (pending.current || conflict || verifyCreate) return;
    const { payload, errors: invalid } = toProgramPayload(draft, saved?.revision);
    if (Object.keys(invalid).length) { showErrors(invalid); return; }
    pending.current = true;
    setBusy(true); setProblem(""); setErrors({});
    try {
      const result = await withSession(token => saved
        ? updateProgram(saved.id, payload, token) : createProgram(payload, token));
      setOriginal(draft);
      setDirty(false); setSaving(false);
      navigate("/app/programs", { replace: true, state: { savedId: result.id } });
    } catch (error) {
      if (saved && error.code === "CONFLICT") {
        setConflict(true);
      } else if (!saved && (error.status === 0 || error.code === "INVALID_RESPONSE" || error.status >= 500)) {
        setVerifyCreate(true);
      } else if (error.status === 422 && form.current?.elements.namedItem(error.details?.field)) {
        showErrors({ [error.details.field]: error.message });
      } else {
        setProblem(error.message);
      }
    } finally {
      pending.current = false; setBusy(false);
    }
  }

  return <section className="panel plan-editor">
    <form ref={form} onSubmit={save} noValidate aria-busy={busy}>
      <fieldset disabled={busy}>
        <FormField name="name" label="Название программы" placeholder="Например, Тренировка груди"
          value={draft.name} error={errors.name} onChange={event => edit({ ...draft, name: event.target.value })} />
        <div className="entry-heading"><h2>Упражнения программы</h2></div>
        {draft.exercises.length ? <ol className="plan-entries">
          {draft.exercises.map((row, index) => <ProgramEntryRow key={row.key} row={row} index={index}
            total={draft.exercises.length} errors={errors}
            onField={(field, value) => updateRows(draft.exercises.map((entry, i) => i === index ? { ...entry, [field]: value } : entry))}
            onMove={offset => updateRows(moveEntry(draft.exercises, index, offset))}
            onRemove={() => updateRows(renumber(draft.exercises.filter((entry, i) => i !== index)))} />)}
        </ol> : <p className="empty">Можно сохранить пустую программу и добавить упражнения позже.</p>}
        <button className="secondary" type="button" onClick={() => setPickerOpen(true)}>+ Добавить упражнение</button>
      </fieldset>
      {problem && <p className="notice error" role="alert">{problem}</p>}
      {conflict && <div className="notice conflict">
        <p role="alert">Программа изменилась в другой вкладке. Ваш черновик сохранён в этой форме.</p>
        <button type="button" className="secondary" disabled={busy} onClick={() => setConfirmReload(true)}>Перечитать</button>
      </div>}
      {verifyCreate && <VerifyCreatedProgram onAllowRetry={() => setVerifyCreate(false)} />}
      <div className="editor-actions button-row">
        <Link className="button secondary" to="/app/programs">Отмена</Link>
        <button type="submit" disabled={busy || conflict || verifyCreate}>{busy ? "Подождите…" : "Сохранить"}</button>
      </div>
    </form>
    {pickerOpen && <ExercisePicker onChoose={choose} onCancel={() => setPickerOpen(false)} />}
    {confirmReload && <ConfirmDialog title="Перечитать программу?" message="Текущий черновик будет заменён сохранённой версией."
      cancelLabel="Остаться" acceptLabel="Перечитать" onCancel={() => setConfirmReload(false)} onAccept={reload} />}
  </section>;
}
