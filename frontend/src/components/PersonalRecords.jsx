import { getRecords } from "../api/statisticsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatWeight } from "../app/weight.js";
import ReadStatus from "./ReadStatus.jsx";

export default function PersonalRecords() {
  const result = useApiRead(getRecords);
  if (result.status !== "ready") return <ReadStatus result={result} />;
  if (!result.data.items.length) return <p className="empty">Пока нет рекордов. Запишите подход с внешним отягощением и хотя бы одним повторением.</p>;
  return <>
    <p className="muted">Максимальный рабочий вес за всё время по подходам с выполненными повторениями.</p>
    <div className="table-wrap"><table className="progress-table" aria-label="Личные рекорды по упражнениям">
      <thead><tr><th scope="col">Упражнение</th><th scope="col">Максимальный вес, кг</th></tr></thead>
      <tbody>{result.data.items.map(record => <tr key={record.exercise_id}>
        <td>{record.exercise_name}</td><td>{formatWeight(record.max_weight)}</td>
      </tr>)}</tbody>
    </table></div>
  </>;
}
