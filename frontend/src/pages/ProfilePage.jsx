import { useEffect, useRef, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { useSession } from "../app/SessionProvider.jsx";
import FormField from "../components/FormField.jsx";
import { profileChanges, profileDraft } from "./profileFields.js";

export default function ProfilePage() {
  const { user, updateProfile } = useSession();
  const { setDirty, setSaving } = useOutletContext();
  const [original, setOriginal] = useState(() => profileDraft(user));
  const [draft, setDraft] = useState(original);
  const [errors, setErrors] = useState({});
  const [notice, setNotice] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const form = useRef(null);
  const dirty = Object.keys(draft).some(key => draft[key] !== original[key]);
  useEffect(() => { setDirty(dirty); setSaving(busy); }, [dirty, busy, setDirty, setSaving]);
  useEffect(() => () => { setDirty(false); setSaving(false); }, [setDirty, setSaving]);

  function bind(key) {
    return {
      name: key, value: draft[key], error: errors[key],
      onChange: event => {
        const value = event.target.value;
        setDraft(previous => ({ ...previous, [key]: value }));
        setErrors(previous => ({ ...previous, [key]: "" }));
        setNotice(""); setProblem("");
      },
    };
  }
  async function save(event) {
    event.preventDefault();
    if (pending.current || !dirty) return;
    const { patch, errors: next } = profileChanges(draft, original);
    setErrors(next);
    if (Object.keys(next).length) {
      form.current.elements.namedItem(Object.keys(next)[0])?.focus();
      return;
    }
    pending.current = true;
    setBusy(true); setNotice(""); setProblem("");
    try {
      const updated = profileDraft(await updateProfile(patch));
      setOriginal(updated); setDraft(updated); setNotice("Изменения сохранены.");
    } catch (error) {
      if (error.details?.field && Object.hasOwn(draft, error.details.field)) {
        setErrors({ [error.details.field]: error.message });
      } else setProblem(error.message);
    } finally {
      setBusy(false);
      pending.current = false;
    }
  }
  return <>
    <div className="section-title"><h1>Мой профиль</h1><p>Личные данные и цель тренировок</p></div>
    <div className="profile-grid">
      <section className="panel">
        <h2>Данные профиля</h2>
        <form ref={form} onSubmit={save} noValidate aria-busy={busy}>
          <fieldset disabled={busy}>
            <FormField label="Имя" autoComplete="given-name" {...bind("name")} />
            <div className="field-pair">
              <FormField label="Рост, см" inputMode="decimal" placeholder="180" {...bind("height")} />
              <FormField label="Масса тела, кг" inputMode="decimal" placeholder="70,5" {...bind("current_weight")} />
            </div>
            <FormField label="Цель тренировок" multiline rows={3} {...bind("goal")} />
            {problem && <p className="notice error" role="alert">{problem}</p>}
            {notice && <p className="notice" role="status">{notice}</p>}
            <button type="submit" disabled={!dirty || busy}>{busy ? "Сохраняем…" : "Сохранить изменения"}</button>
          </fieldset>
        </form>
      </section>
      <aside className="panel account-card">
        <h2>Учётная запись</h2><dl><dt>Электронная почта</dt><dd>{user.email}</dd></dl>
      </aside>
    </div>
  </>;
}
