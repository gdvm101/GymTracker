import { useCallback, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import { decideRequest, getFriendProfile, listFriends, listRequests, removeFriend, searchUsers, sendRequest } from "../api/socialApi.js";
import useApiRead from "../api/useApiRead.js";
import { useSession } from "../app/SessionProvider.jsx";
import { formatWeight } from "../app/weight.js";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import ReadStatus from "../components/ReadStatus.jsx";
import useModalDialog from "../components/useModalDialog.js";

function displayName(person) {
  return person.name.trim() || "Пользователь №" + person.id;
}

function FriendMetrics({ profile }) {
  const showWeight = Object.hasOwn(profile, "current_weight");
  const showCount = Object.hasOwn(profile, "workout_count");
  if (!showWeight && !showCount) return null;
  return <dl className="friend-metrics">
    {showWeight && <div>
      <dt>Масса тела</dt>
      <dd>{profile.current_weight === null ? "Не указана" : formatWeight(profile.current_weight) + " кг"}</dd>
    </div>}
    {showCount && <div>
      <dt>Всего тренировок</dt>
      <dd>{profile.workout_count}</dd>
    </div>}
  </dl>;
}

function FriendCard({ id, onClose }) {
  const ref = useModalDialog();
  const load = useCallback(signal => getFriendProfile(id, signal), [id]);
  const profile = useApiRead(load);
  return <dialog ref={ref} aria-labelledby="friend-title" onCancel={onClose}>
    <h2 id="friend-title">Профиль друга</h2>
    {profile.error?.status === 404
      ? <p role="alert">Профиль недоступен. Обновите список друзей.</p>
      : <ReadStatus result={profile} />}
    {profile.status === "ready" && <>
      <p className="friend-name">{displayName(profile.data)}</p>
      {import.meta.env.GYMTRACKER_PRIVACY && <FriendMetrics profile={profile.data} />}
    </>}
    <div className="button-row dialog-actions">
      <button type="button" className="secondary" onClick={onClose}>Закрыть</button>
    </div>
  </dialog>;
}

function UserSearch({ friends, incoming, busy, onInvite, revision }) {
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const load = useCallback(signal => query ? searchUsers(query, signal) : [], [query, revision]);
  const results = useApiRead(load);
  const friendIds = new Set(friends.data?.map(person => person.id));
  const incomingIds = new Set(incoming.data?.map(item => item.sender.id));

  function search(event) {
    event.preventDefault();
    const field = event.currentTarget.elements.namedItem("q");
    const name = field.value.trim();
    if (!name) {
      setError("Введите имя или часть имени.");
      field.focus();
      return;
    }
    if (name === query) results.retry();
    else setQuery(name);
  }

  function status(person) {
    if (friendIds.has(person.id)) return "Уже в друзьях";
    if (incomingIds.has(person.id)) return "Во входящих";
    if (person.pending) return "Запрос отправлен";
    return "";
  }

  return <section className="panel friend-search" aria-labelledby="search-title">
    <h2 id="search-title">Поиск пользователей</h2>
    <form onSubmit={search} role="search">
      <input type="search" name="q" maxLength={120} aria-label="Имя пользователя"
        placeholder="Поиск пользователя по имени…" autoComplete="off"
        aria-invalid={!!error} aria-describedby={error ? "query-error" : undefined}
        onChange={() => { setError(""); setQuery(""); }} />
      <button type="submit">Найти</button>
    </form>
    {error && <p role="alert" id="query-error" className="notice error">{error}</p>}
    {query && <ReadStatus result={results} />}
    {query && results.status === "ready" && (results.data.length
      ? <ul className="friend-list">{results.data.map(person => {
        const label = status(person);
        return <li key={person.id}>
          <strong className="friend-name">{displayName(person)}</strong>
          <button type="button" className="secondary" onClick={() => onInvite(person)}
            disabled={busy || !!label || friends.status === "loading" || incoming.status === "loading"}>
            {label || "Добавить в друзья"}
          </button>
        </li>;
      })}</ul>
      : <p className="empty" role="status">Никого не нашли. Попробуйте другую часть имени.</p>)}
  </section>;
}

function MyFriends({ friends, busy, onRemove }) {
  const [selectedId, select] = useState(null);
  const [openId, setOpenId] = useState(null);
  const [confirm, setConfirm] = useState(false);
  const selected = friends.data?.find(person => person.id === selectedId);

  return <section className="panel" aria-labelledby="friends-title">
    <h2 id="friends-title">Мои друзья</h2>
    <ReadStatus result={friends} />
    {friends.status === "ready" && (friends.data.length ? <>
      <div className="table-wrap">
        <table className="plans-table" aria-label="Мои друзья">
          <thead><tr><th>Имя</th><th>Профиль</th></tr></thead>
          <tbody>{friends.data.map(person => <tr key={person.id} data-selected={selectedId === person.id}
            onClick={() => select(person.id)}>
            <td><label className="radio-name"><input type="radio" name="friend" checked={selectedId === person.id}
              onChange={() => select(person.id)} />{displayName(person)}</label></td>
            <td><button type="button" className="text-action" disabled={busy}
              onClick={() => setOpenId(person.id)}>Просмотреть</button></td>
          </tr>)}</tbody>
        </table>
      </div>
      <button type="button" className="secondary list-actions" disabled={busy || !selected}
        onClick={() => setConfirm(true)}>Удалить из друзей</button>
    </> : <p className="empty">Список друзей пока пуст.</p>)}
    {openId && <FriendCard id={openId} onClose={() => setOpenId(null)} />}
    {confirm && selected && <ConfirmDialog title="Удалить из друзей?"
      message={`Вы и ${displayName(selected)} больше не будете в списках друзей друг друга.`}
      cancelLabel="Отмена" acceptLabel="Удалить" onCancel={() => setConfirm(false)}
      onAccept={() => { setConfirm(false); onRemove(selected); }} />}
  </section>;
}

function IncomingRequests({ incoming, busy, onDecide }) {
  return <section className="panel" aria-labelledby="incoming-title">
    <h2 id="incoming-title">Входящие запросы</h2>
    <ReadStatus result={incoming} />
    {incoming.status === "ready" && (incoming.data.length
      ? <ul className="friend-list">{incoming.data.map(item => <li key={item.id}>
        <strong className="friend-name">{displayName(item.sender)}</strong>
        <div className="button-row">
          <button type="button" disabled={busy} onClick={() => onDecide(item, "accept")}>Принять</button>
          <button type="button" className="secondary" disabled={busy}
            onClick={() => onDecide(item, "reject")}>Отклонить</button>
        </div>
      </li>)}</ul>
      : <p className="empty">Входящих запросов нет.</p>)}
  </section>;
}

export default function FriendsPage() {
  const { user, withSession } = useSession();
  const { setSaving } = useOutletContext();
  const friends = useApiRead(listFriends);
  const incoming = useApiRead(listRequests);
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [problem, setProblem] = useState("");

  function reload() {
    friends.retry();
    incoming.retry();
    setRevision(value => value + 1);
  }

  async function change(operation, message) {
    if (busy) return;
    setBusy(true);
    setSaving(true);
    setNotice("");
    setProblem("");
    try {
      await withSession(operation);
      setNotice(message);
    } catch (error) {
      if (error.status === 409 || error.status === 404) {
        setProblem("Состояние запроса или дружбы изменилось. Проверьте обновлённые списки.");
      } else {
        setProblem(error.message);
      }
    } finally {
      // Re-read after an interrupted response as well. The server may have committed the change.
      reload();
      setBusy(false);
      setSaving(false);
    }
  }

  return <>
    <div className="section-title page-heading">
      <h1>Друзья</h1>
      <button type="button" className="secondary" disabled={busy}
        onClick={() => { setProblem(""); setNotice(""); reload(); }}>Обновить</button>
    </div>
    {!user.name.trim() && <p className="muted">Чтобы друзья могли найти вас, укажите имя в <Link to="/app/profile">профиле</Link>.</p>}
    {problem && <p role="alert" className="notice error">{problem}</p>}
    {notice && <p role="status" className="notice">{notice}</p>}
    <UserSearch friends={friends} incoming={incoming} busy={busy} revision={revision}
      onInvite={person => change(token => sendRequest(person.id, token), "Запрос в друзья отправлен.")} />
    <div className="overview-grid friends-grid">
      <MyFriends friends={friends} busy={busy}
        onRemove={person => change(token => removeFriend(person.id, token), "Пользователь удалён из друзей.")} />
      <IncomingRequests incoming={incoming} busy={busy}
        onDecide={(item, action) => change(token => decideRequest(item.id, action, token),
          action === "accept" ? "Запрос принят." : "Запрос отклонён.")} />
    </div>
  </>;
}
