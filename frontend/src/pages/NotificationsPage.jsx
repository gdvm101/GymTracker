import { Link } from "react-router-dom";
import { listNotifications } from "../api/notificationsApi.js";
import useApiRead from "../api/useApiRead.js";
import ReadStatus from "../components/ReadStatus.jsx";

function eventDescription() {
  if (!import.meta.env.GYMTRACKER_FRIENDS) return "Достижения вашего аккаунта";
  if (!import.meta.env.GYMTRACKER_ACHIEVEMENTS) return "Входящие запросы в друзья";
  return "Запросы дружбы и достижения вашего аккаунта";
}

function EventsTable({ events }) {
  const format = new Intl.DateTimeFormat("ru-RU", {
    timeZone: import.meta.env.GYMTRACKER_APP_TZ, dateStyle: "short", timeStyle: "short",
  });
  return <table className="events-table" aria-labelledby="latest-events">
    <thead><tr>
      <th scope="col">Когда</th><th scope="col">Событие</th><th scope="col">Действие</th>
    </tr></thead>
    <tbody>{events.map(event => <tr key={event.id}>
      <td><time dateTime={event.created_at}>{format.format(new Date(event.created_at))}</time></td>
      <td>{event.title}</td>
      <td>{event.kind === "achievement_awarded"
        ? <Link to="/app/profile#profile-achievements">Открыть достижение</Link>
        : <Link to="/app/friends#incoming-title">Перейти к запросам в друзья</Link>}
      </td>
    </tr>)}</tbody>
  </table>;
}

export default function NotificationsPage() {
  const result = useApiRead(listNotifications);
  return <>
    <div className="section-title">
      <h1>Уведомления</h1>
      <p>{eventDescription()}</p>
    </div>
    <section className="panel" aria-labelledby="latest-events">
      <h2 id="latest-events">Последние события</h2>
      <ReadStatus result={result} />
      {result.status === "ready" && (result.data.length
        ? <EventsTable events={result.data} />
        : <p className="empty" role="status">Уведомлений пока нет.</p>)}
      {result.status !== "error" &&
        <button type="button" className="secondary" disabled={result.status === "loading"}
          onClick={result.retry}>Обновить</button>}
    </section>
  </>;
}
