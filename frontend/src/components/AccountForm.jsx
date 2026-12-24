import { useLayoutEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import FormField from "./FormField.jsx";

export default function AccountForm({ registration, initialEmail = "", notice, onSubmit, embedded = false }) {
  const canRemember = import.meta.env.GYMTRACKER_REMEMBER_ME && !registration;
  const [email, setEmail] = useState(initialEmail);
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [remember, setRemember] = useState(false);
  const [errors, setErrors] = useState({});
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const form = useRef(null);

  const fieldToFocus = useRef(null);

  useLayoutEffect(() => {
    if (busy || !fieldToFocus.current) return;
    form.current?.elements.namedItem(fieldToFocus.current)?.focus();
    fieldToFocus.current = null;
  }, [busy, errors]);

  function edit(field, setter, value) {
    setter(value);
    setErrors(previous => ({ ...previous, [field]: "" }));
    setProblem("");
  }
  function showErrors(next) {
    fieldToFocus.current = Object.keys(next)[0];
    setErrors(next);
  }
  async function submit(event) {
    event.preventDefault();
    if (pending.current) return;
    const address = email.trim();
    const next = {};
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/u.test(address) || [...address].length > 254) {
      next.email = "Введите полный адрес электронной почты.";
    }
    const size = [...password].length;
    if (size < (registration ? 8 : 1) || size > 128) {
      next.password = registration ? "Введите от 8 до 128 символов." : "Введите пароль длиной до 128 символов.";
    }
    if (registration && confirmation !== password) next.confirmation = "Пароли должны совпадать.";
    setProblem("");
    if (Object.keys(next).length) { showErrors(next); return; }
    setErrors({});
    pending.current = true;
    setBusy(true);
    try {
      const credentials = { email: address, password };
      if (canRemember) credentials.remember_me = remember;
      await onSubmit(credentials);
    } catch (error) {
      const field = error.details?.field;
      if (error.code === "INVALID_CREDENTIALS") showErrors({ password: error.message });
      else if (field === "email") showErrors({ email: error.code === "EMAIL_TAKEN" ? error.message : "Проверьте адрес электронной почты." });
      else if (field === "password") showErrors({ password: error.message });
      else setProblem(error.message);
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  const fields = <>
    {problem && <p className="notice error" role="alert">{problem}</p>}
    <form ref={form} onSubmit={submit} noValidate aria-busy={busy}>
      <fieldset disabled={busy}>
        <FormField name="email" autoFocus={embedded} label="Электронная почта" type="email" autoComplete="email" required
          placeholder="name@example.com" value={email} onChange={e => edit("email", setEmail, e.target.value)} error={errors.email} />
        <FormField name="password" label="Пароль" type="password" required
          autoComplete={registration ? "new-password" : "current-password"}
          value={password} onChange={e => edit("password", setPassword, e.target.value)} error={errors.password}
          hint={registration ? "От 8 до 128 символов" : undefined} />
        {registration && <FormField name="confirmation" label="Подтверждение пароля" type="password" required autoComplete="new-password"
          value={confirmation} onChange={e => edit("confirmation", setConfirmation, e.target.value)} error={errors.confirmation} />}
        {canRemember && <label className="remember-me">
          <input type="checkbox" name="remember_me" autoComplete="off" checked={remember}
            onChange={e => setRemember(e.target.checked)} />
          Запомнить меня
        </label>}
        <button className="full" type="submit">{busy ? "Отправляем…" : registration ? "Создать аккаунт" : "Войти"}</button>
      </fieldset>
    </form>
  </>;

  if (embedded) return fields;
  return <main className="auth-main">
    <section className="panel auth-card">
      <h1>{registration ? "Регистрация" : "Вход в GymTracker"}</h1>
      <p className="muted">{registration ? "Создайте аккаунт для личного дневника." : "Введите данные своей учётной записи."}</p>
      {notice && <p className="notice" role="status">{notice}</p>}
      {fields}
      <p className="form-switch">{registration ? "Уже зарегистрированы?" : "Нет аккаунта?"}{" "}
        <Link to={registration ? "/login" : "/register"}>{registration ? "Войти" : "Зарегистрироваться"}</Link>
      </p>
    </section>
  </main>;
}
