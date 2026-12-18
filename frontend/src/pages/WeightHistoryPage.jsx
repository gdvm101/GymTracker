import { useEffect, useRef, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import { addWeight, listWeights, updateWeight } from "../api/weightApi.js";
import useApiRead from "../api/useApiRead.js";
import { useSession } from "../app/SessionProvider.jsx";
import { formatCalendarDate, measurementToday } from "../app/calendar.js";
import { formatWeight } from "../app/weight.js";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import FormField from "../components/FormField.jsx";
import ReadStatus from "../components/ReadStatus.jsx";
import { measurementChanges, measurementDraft } from "./measurementFields.js";

export default function WeightHistoryPage() {
  const history = useApiRead(listWeights);
  const { withSession } = useSession();
  const { setDirty, setSaving } = useOutletContext();
  const [editing, setEditing] = useState(null);
  const [initial, setInitial] = useState(() => measurementDraft());
  const [draft, setDraft] = useState(initial);
  const [errors, setErrors] = useState({});
  const [notice, setNotice] = useState("");
  const [problem, setProblem] = useState("");
  const [uncertain, setUncertain] = useState(null);
  const [switchTo, setSwitchTo] = useState(null);
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const form = useRef(null);
  const dirty = draft.measured_on !== initial.measured_on || draft.weight !== initial.weight;
  const latest = history.data?.at(-1);

  useEffect(() => { setDirty(dirty); setSaving(busy); }, [dirty, busy, setDirty, setSaving]);
  useEffect(() => () => { setDirty(false); setSaving(false); }, [setDirty, setSaving]);

  function openForm(row = null) {
    const next = measurementDraft(row);
    setEditing(row); setInitial(next); setDraft(next);
    setErrors({}); setProblem(""); setNotice(""); setUncertain(null); setSwitchTo(null);
    if (row) form.current?.elements.namedItem("weight")?.focus();
  }

  function bind(name) {
    return { name, value: draft[name], error: errors[name], onChange: event => {
      const value = event.target.value;
      setDraft(previous => ({ ...previous, [name]: value }));
      setErrors(previous => ({ ...previous, [name]: "" }));
      setProblem(""); setNotice("");
    } };
  }

  function showErrors(next) {
    setErrors(next);
    form.current.elements.namedItem(Object.keys(next)[0])?.focus();
  }

  async function save(event) {
    event.preventDefault();
    if (pending.current || uncertain) return;
    const { errors: next, patch } = measurementChanges(draft, editing);
    setProblem(""); setNotice("");
    if (Object.keys(next).length) { showErrors(next); return; }
    if (!Object.keys(patch).length) { openForm(); setNotice("Значения совпадают с сохранёнными."); return; }
    pending.current = true; setBusy(true);
    try {
      await withSession(token => editing ? updateWeight(editing.id, patch, token) : addWeight(patch, token));
      openForm(); setNotice(editing ? "Измерение исправлено." : "Измерение сохранено.");
      history.retry();
    } catch (error) {
      const field = error.details?.field;
      if (error.code === "CONFLICT" && field === "measured_on") {
        showErrors({ measured_on: "На эту дату уже есть измерение. Выберите другую дату или исправьте существующую запись." });
        history.retry();
      } else if (error.code === "INVALID_INPUT" && (field === "weight" || field === "measured_on")) {
        showErrors({ [field]: field === "weight" ? "Введите положительную массу с точностью до сотых." : "Проверьте дату измерения. Будущая дата недопустима." });
      } else if (error.status === 0 || error.status >= 500 || error.code === "INVALID_RESPONSE") {
        setUncertain({ id: editing?.id, patch });
        setProblem("Подтверждение не пришло. Сверьте запись с журналом перед повторной отправкой.");
      } else setProblem(error.message);
    } finally {
      pending.current = false; setBusy(false);
    }
  }

  async function checkSave() {
    if (pending.current || !uncertain) return;
    pending.current = true; setBusy(true);
    try {
      const rows = await withSession(() => listWeights());
      const row = uncertain.id ? rows.find(item => item.id === uncertain.id)
        : rows.find(item => item.measured_on === uncertain.patch.measured_on);
      if (row && Object.entries(uncertain.patch).every(([key, value]) => row[key] === value)) {
        openForm(); setNotice("В журнале есть запись с указанными значениями.");
      } else {
        setUncertain(null); setProblem("В журнале другие данные. Проверьте форму перед сохранением.");
      }
      history.retry();
    } catch (error) {
      setProblem(error.message + " Повторите сверку с журналом.");
    } finally {
      pending.current = false; setBusy(false);
    }
  }

  return <>
    <div className="section-title"><h1>История массы тела</h1></div>
    <div className="measurement-layout">
      <section className="metric" aria-labelledby="weight-current">
        <h2 id="weight-current">Текущая масса</h2>
        {latest ? <>
          <strong>{formatWeight(latest.weight)} кг</strong>
          <small>Последнее измерение · <time dateTime={latest.measured_on}>{formatCalendarDate(latest.measured_on)}</time></small>
        </> : <p className="muted">{history.status === "ready" ? "Измерений пока нет." :
          history.status === "error" ? "Не удалось загрузить измерения." : "Загружаем…"}</p>}
      </section>
      <section className="panel" aria-labelledby="weight-editor">
        <h2 id="weight-editor">{editing ? "Изменить измерение" : "Добавить измерение"}</h2>
        <form ref={form} noValidate onSubmit={save} aria-busy={busy} aria-labelledby="weight-editor">
          <fieldset disabled={busy || Boolean(uncertain)}>
            <div className="field-pair">
              <FormField label="Дата" type="date" required max={measurementToday()} {...bind("measured_on")} />
              <FormField label="Вес, кг" type="text" inputMode="decimal" required placeholder="70,5" {...bind("weight")} />
            </div>
            <div className="button-row">
              <button type="submit" disabled={Boolean(editing) && !dirty}>
                {busy ? "Сохраняем…" : editing ? "Сохранить исправление" : "Сохранить измерение"}
              </button>
              {(editing || dirty) && <button className="secondary" type="button" onClick={() => openForm()}>Отменить</button>}
            </div>
          </fieldset>
          {problem && <p className="notice error" role="alert">{problem}</p>}
          {uncertain && <button className="secondary" type="button" disabled={busy} onClick={checkSave}>Проверить сохранение</button>}
          {notice && <p className="notice" role="status">{notice}</p>}
        </form>
      </section>
      <section className="panel measurement-log" aria-labelledby="weight-log">
        <h2 id="weight-log">Измерения</h2>
        <ReadStatus result={history} />
        {history.status === "ready" && (history.data.length ? <div className="table-wrap">
          <table aria-labelledby="weight-log"><thead><tr><th scope="col">Дата</th><th scope="col">Масса тела, кг</th><th scope="col">Действие</th></tr></thead>
            <tbody>{history.data.map(row => <tr key={row.id}>
              <td><time dateTime={row.measured_on}>{formatCalendarDate(row.measured_on)}</time></td>
              <td>{formatWeight(row.weight)}</td>
              <td><button className="text-action" type="button" disabled={busy || Boolean(uncertain) || editing?.id === row.id}
                onClick={() => dirty ? setSwitchTo(row) : openForm(row)}>Изменить</button></td>
            </tr>)}</tbody>
          </table>
        </div> : <p className="empty">Добавьте первое измерение, чтобы начать историю.</p>)}
        <div className="measurement-footer">
          <p className="muted">В профиле отображается масса за самую позднюю дату.</p>
          <Link className="button secondary" to="/app/stats">К статистике</Link>
        </div>
      </section>
    </div>
    {switchTo && <ConfirmDialog title="Перейти к другой записи?" message="Введённые изменения будут потеряны."
      cancelLabel="Остаться" acceptLabel="Перейти" onCancel={() => setSwitchTo(null)} onAccept={() => openForm(switchTo)} />}
  </>;
}
