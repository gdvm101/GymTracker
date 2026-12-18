import { useEffect, useState } from "react";
import { authApi } from "../api/authApi.js";
import useApiRead from "../api/useApiRead.js";
import { useSession } from "../app/SessionProvider.jsx";
import ReadStatus from "./ReadStatus.jsx";

function PrivacyForm({ initial, onDirty, busy, onBusy }) {
  const { withSession } = useSession();
  const [saved, setSaved] = useState(initial);
  const [draft, setDraft] = useState(initial);
  const [unconfirmed, setUnconfirmed] = useState([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const changed = Object.keys(draft).filter(key => draft[key] !== saved[key] || unconfirmed.includes(key));
  const dirty = changed.length > 0;
  useEffect(() => { onDirty(dirty); }, [dirty, onDirty]);

  function choose(event) {
    const { name, value } = event.target;
    setDraft(previous => ({ ...previous, [name]: value === "friends" }));
    setNotice("");
    setError("");
  }

  async function save(event) {
    event.preventDefault();
    if (busy || !dirty) return;
    const patch = Object.fromEntries(changed.map(key => [key, draft[key]]));
    onBusy(true);
    setNotice("");
    setError("");
    let current;
    try {
      current = await withSession(token => authApi.updateSettings(patch, token));
    } catch (problem) {
      if (problem.code === "NETWORK_ERROR" || problem.code === "INVALID_RESPONSE" || problem.status >= 500) {
        // A lost response can follow a committed PATCH. Verify with a read instead of resending it.
        try {
          current = await withSession(() => authApi.getSettings());
        } catch {
          setUnconfirmed(changed);
          setError("Не удалось проверить сохранение. Проверьте подключение и сохраните настройки ещё раз.");
        }
      } else {
        setError(problem.message);
      }
    } finally {
      onBusy(false);
    }
    if (!current) return;
    // Keep unsaved choices, but accept concurrent changes to the other field.
    setSaved(current);
    setDraft({ ...current, ...patch });
    setUnconfirmed([]);
    if (changed.some(key => current[key] !== draft[key])) {
      setError("Изменения не сохранились. Проверьте выбор и повторите сохранение.");
    } else {
      setNotice("Настройки сохранены.");
    }
  }

  return <form onSubmit={save} aria-busy={busy}>
    <fieldset disabled={busy}>
      <div className="field">
        <label htmlFor="share-weight">Масса тела</label>
        <select id="share-weight" name="show_weight_to_friends" onChange={choose}
          value={draft.show_weight_to_friends ? "friends" : "private"}>
          <option value="private">Только я</option>
          <option value="friends">Друзья</option>
        </select>
      </div>
      <div className="field">
        <label htmlFor="share-stats">Статистика тренировок</label>
        <select id="share-stats" name="show_stats_to_friends" onChange={choose}
          value={draft.show_stats_to_friends ? "friends" : "private"} aria-describedby="share-stats-note">
          <option value="private">Только я</option>
          <option value="friends">Друзья</option>
        </select>
        <small id="share-stats-note">Общее число тренировок за всё время.</small>
      </div>
      {error && <p className="notice error" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}
      <button className="full" type="submit" disabled={!dirty || busy}>
        {busy ? "Сохраняем…" : "Сохранить настройки"}
      </button>
    </fieldset>
  </form>;
}

export default function PrivacySettings({ onDirty, busy, onBusy }) {
  const settings = useApiRead(authApi.getSettings);
  return <section className="panel privacy-settings" aria-labelledby="privacy-title">
    <h2 id="privacy-title">Приватность</h2>
    <ReadStatus result={settings} />
    {settings.status === "ready" &&
      <PrivacyForm initial={settings.data} onDirty={onDirty} busy={busy} onBusy={onBusy} />}
  </section>;
}
