import { useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { deleteProgram } from "../api/programsApi.js";
import { useSession } from "../app/SessionProvider.jsx";
import ConfirmDialog from "./ConfirmDialog.jsx";

export default function DeleteProgramButton({ program, onRefresh }) {
  const { withSession } = useSession();
  const { setSaving } = useOutletContext();
  const [target, setTarget] = useState(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);
  const pending = useRef(false);

  async function confirm() {
    if (!target || pending.current) return;
    pending.current = true;
    setTarget(null);
    setBusy(true);
    setSaving(true);
    let confirmed = false;
    try {
      const response = await withSession(token => deleteProgram(target.id, token));
      confirmed = response === null;
    } catch (error) {
      // A lost response or a stale row needs a fresh list, never an automatic second DELETE.
      const checkList = error.status === 404 || error.status === 0 ||
        error.status >= 500 || error.code === "INVALID_RESPONSE";
      if (!checkList) {
        setProblem({ id: target.id, message: error.message });
        return;
      }
    } finally {
      pending.current = false;
      setBusy(false);
      setSaving(false);
    }
    onRefresh(target, confirmed);
  }

  return <>
    <button type="button" className="secondary delete-program" disabled={busy || !program}
      onClick={() => { setProblem(null); setTarget(program); }}>
      {busy ? "Удаляем…" : "Удалить"}
    </button>
    {problem && problem.id === program?.id && <p className="notice error" role="alert">{problem.message}</p>}
    {target && <ConfirmDialog title="Удалить программу?"
      message={<>Программа «<strong>{target.name}</strong>» и её план упражнений будут удалены.
        Выполненные тренировки и подходы сохранятся.</>}
      cancelLabel="Отмена" acceptLabel="Удалить"
      onCancel={() => setTarget(null)} onAccept={confirm} />}
  </>;
}
