import { useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { useSession } from "../app/SessionProvider.jsx";
import ConfirmDialog from "./ConfirmDialog.jsx";

export default function DeleteButton({ item, title, describe, remove, onRefresh }) {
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
      const response = await withSession(token => remove(target.id, token));
      confirmed = response === null;
    } catch (error) {
      // Resolve an uncertain outcome by reading the current data before another attempt.
      const needsRefresh = error.status === 404 || error.status === 0 ||
        error.status >= 500 || error.code === "INVALID_RESPONSE";
      if (!needsRefresh) {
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
    <button type="button" className="secondary delete-action" disabled={busy || !item}
      onClick={() => { setProblem(null); setTarget(item); }}>
      {busy ? "Удаляем…" : "Удалить"}
    </button>
    {problem && problem.id === item?.id && <p className="notice error" role="alert">{problem.message}</p>}
    {target && <ConfirmDialog title={title} message={describe(target)}
      cancelLabel="Отмена" acceptLabel="Удалить"
      onCancel={() => setTarget(null)} onAccept={confirm} />}
  </>;
}
