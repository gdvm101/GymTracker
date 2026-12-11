import { listPrograms } from "../api/programsApi.js";
import useApiRead from "../api/useApiRead.js";
import ReadStatus from "./ReadStatus.jsx";

export default function VerifyCreatedProgram({ onAllowRetry }) {
  const list = useApiRead(listPrograms);
  return <section aria-label="Проверка сохранения" className="verification">
    <h2>Проверьте список программ</h2>
    <p>Сервер мог сохранить программу до потери связи. Откройте запись для сверки или повторите сохранение, если её нет.</p>
    <ReadStatus result={list} />
    {list.status === "ready" && <>
      {list.data.length ? <ul>{list.data.map(row => <li key={row.id}>
        <a href={"/app/programs/" + row.id} target="_blank" rel="noreferrer">{row.name}</a>
        <span> · упражнений {row.exercise_count}</span>
      </li>)}</ul> : <p>Список программ пуст.</p>}
      <div className="button-row">
        <button type="button" className="secondary" onClick={list.retry}>Обновить список</button>
        <button type="button" onClick={onAllowRetry}>Программы нет, разрешить повтор</button>
      </div>
    </>}
  </section>;
}
