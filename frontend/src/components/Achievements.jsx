import { listAwards } from "../api/socialApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatAwardDate } from "../app/calendar.js";
import ReadStatus from "./ReadStatus.jsx";

export default function Achievements() {
  const result = useApiRead(listAwards);
  return <section className="panel profile-achievements" aria-labelledby="profile-achievements">
    <h2 id="profile-achievements" tabIndex={-1}>Мои достижения</h2>
    <ReadStatus result={result} />
    {result.status === "ready" && (result.data.length ? (
      <div className="table-wrap"><table className="progress-table" aria-label="Полученные достижения">
        <thead><tr><th scope="col">Достижение</th><th scope="col">Дата выдачи</th></tr></thead>
        <tbody>{result.data.map(award => <tr key={award.code}>
          <td>{award.title}</td><td><time dateTime={award.awarded_at}>{formatAwardDate(award.awarded_at)}</time></td>
        </tr>)}</tbody>
      </table></div>
    ) : <p className="empty">Пока нет достижений. Награды выдаются за 1, 10 и 100 сохранённых тренировок.</p>)}
  </section>;
}
