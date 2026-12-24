import { useEffect, useRef, useState } from "react";
import { getAnswer } from "../api/aiApi.js";
import { useSession } from "../app/SessionProvider.jsx";
import FormField from "../components/FormField.jsx";
import { prepareQuestion } from "./aiFields.js";

export default function AiPage() {
  const { withSession } = useSession();
  const [fields, setFields] = useState({
    mode: "text", text: "", period: "all", date_from: "", date_to: "",
    goal: "", duration_min: "45", equipment: "",
  });
  const [errors, setErrors] = useState({});
  const [answer, setAnswer] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef(null);

  useEffect(() => () => pending.current?.abort(), []);

  function edit(event) {
    const { name, value } = event.target;
    setFields(current => ({ ...current, [name]: value }));
    setErrors({});
    setProblem("");
    setAnswer("");
  }

  function field(name) {
    return { name, value: fields[name], onChange: edit, error: errors[name] };
  }

  async function submit(event) {
    event.preventDefault();
    if (pending.current) return;
    const { body, errors: issues } = prepareQuestion(fields);
    const form = event.currentTarget;
    for (const date of form.querySelectorAll('input[type="date"]')) {
      if (date.validity.badInput) issues[date.name] = "Укажите корректную дату.";
    }
    setErrors(issues);
    setProblem("");
    setAnswer("");
    const first = Object.keys(issues)[0];
    if (first) {
      form.elements.namedItem(first).focus();
      return;
    }
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    try {
      const text = await withSession(token => getAnswer(body, token, controller.signal));
      if (!controller.signal.aborted) setAnswer(text);
    } catch (error) {
      if (!controller.signal.aborted) setProblem(error.message);
    } finally {
      pending.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return <>
    <div className="section-title"><h1>AI-помощник</h1></div>
    <form className="panel ai-form" aria-label="Запрос помощнику" onSubmit={submit} noValidate>
      <fieldset disabled={busy}>
        <div className="field">
          <label htmlFor="ai-mode">Режим</label>
          <select id="ai-mode" name="mode" value={fields.mode} onChange={edit}>
            <option value="text">Вопрос</option>
            <option value="history">Анализ истории</option>
            <option value="sample">Пример тренировки</option>
          </select>
        </div>
        {fields.mode === "text" && <FormField {...field("text")} label="Вопрос" required multiline rows={3}
          placeholder="Как выбрать рабочий вес для жима гантелей?"
          hint="До 1000 знаков. Внешний сервис получит только текст вопроса." />}
        {fields.mode === "history" && <>
          <div className="field">
            <label htmlFor="ai-period">Период истории</label>
            <select id="ai-period" name="period" value={fields.period} onChange={edit}>
              <option value="all">За всё время</option>
              <option value="7">Последние 7 дней</option>
              <option value="30">Последние 30 дней</option>
              <option value="custom">Свой период</option>
            </select>
          </div>
          {fields.period === "custom" && <div className="field-pair">
            <FormField {...field("date_from")} label="Дата начала" type="date" />
            <FormField {...field("date_to")} label="Дата окончания" type="date" />
          </div>}
          <p className="muted">Внешний сервис получит даты, упражнения и подходы за выбранный период.
            В анализ войдут до 20 ваших последних тренировок.</p>
        </>}
        {fields.mode === "sample" && <>
          <FormField {...field("goal")} label="Цель" required placeholder="Увеличение силы" />
          <div className="field-pair">
            <FormField {...field("duration_min")} label="Длительность, мин" required type="number"
              min="1" max="180" step="1" inputMode="numeric" />
            <FormField {...field("equipment")} label="Оборудование" placeholder="Гантели, скамья" hint="Необязательно" />
          </div>
        </>}
        <button type="submit">{busy ? "Отправляем…" : "Отправить"}</button>
      </fieldset>
    </form>
    <section className="panel ai-answer" aria-labelledby="ai-result">
      <h2 id="ai-result">Ответ помощника</h2>
      <div role="status" aria-live="polite">
        {busy && <p className="muted">Ждём ответ помощника…</p>}
        {answer && <p>{answer}</p>}
        {!busy && !answer && !problem && <p className="empty">Ответ появится после отправки запроса.</p>}
      </div>
      {problem && <p className="notice error" role="alert">{problem}</p>}
      <footer className="muted">Ответ носит информационный характер. По медицинским вопросам обратитесь к врачу.</footer>
    </section>
  </>;
}
