import { useCallback, useRef, useState } from "react";
import { useNavigate, useOutletContext, useParams } from "react-router-dom";
import { createGroup, getRanking, joinGroup, leaveGroup, listGroups, listMembers } from "../api/groupsApi.js";
import useApiRead from "../api/useApiRead.js";
import { useSession } from "../app/SessionProvider.jsx";
import { displayName } from "../app/person.js";
import ChartPeriod from "../components/ChartPeriod.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import FormField from "../components/FormField.jsx";
import ReadStatus from "../components/ReadStatus.jsx";

function NewGroup({ busy, onCreate }) {
  const [name, setName] = useState("");
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    const value = name.trim();
    if (!value || [...value].length > 120 || value.includes("\0")) {
      setError("Введите название группы от 1 до 120 знаков.");
      event.currentTarget.elements.namedItem("name").focus();
      return;
    }
    if (await onCreate(value)) setName("");
  }

  return <section className="panel" aria-labelledby="create-group">
    <h2 id="create-group">Новая группа</h2>
    <form className="group-form" onSubmit={submit} noValidate>
      <FormField label="Название" name="name" value={name} placeholder="Силовые тренировки"
        required disabled={busy} error={error} onChange={event => { setName(event.target.value); setError(""); }} />
      <button type="submit" disabled={busy}>Создать группу</button>
    </form>
  </section>;
}

function GroupCatalogue({ groups, selected, busy, onSelect, onChange }) {
  const [leaving, setLeaving] = useState(null);
  const nameCounts = new Map();
  for (const group of groups.data ?? []) {
    nameCounts.set(group.name, (nameCounts.get(group.name) ?? 0) + 1);
  }
  return <section className="panel" aria-labelledby="catalogue-title">
    <h2 id="catalogue-title">Список групп</h2>
    <ReadStatus result={groups} />
    {groups.status === "ready" && (groups.data.length
      ? <div className="group-catalogue">
        <div className="table-wrap">
          <table className="plans-table" aria-label="Группы">
            <thead><tr><th>Название</th><th>Участие</th></tr></thead>
            <tbody>{groups.data.map(group => <tr key={group.id} data-selected={selected?.id === group.id}
              onClick={event => {
                if (!busy && !event.target.closest("label")) onSelect(group.id);
              }}>
              <td><label className="radio-name">
                <input type="radio" name="group" disabled={busy} checked={selected?.id === group.id}
                  onChange={() => onSelect(group.id)} />
                <bdi>{group.name}{nameCounts.get(group.name) > 1 && <small className="muted"> №{group.id}</small>}</bdi>
              </label></td>
              <td>{group.joined ? "Участник" : "Можно вступить"}</td>
            </tr>)}</tbody>
          </table>
        </div>
        <div className="group-actions">
          <button type="button" disabled={busy || !selected || selected.joined}
            onClick={() => onChange(selected)}>Вступить</button>
          <button type="button" className="secondary" disabled={busy || !selected?.joined}
            onClick={() => setLeaving(selected)}>Покинуть</button>
        </div>
      </div>
      : <p className="empty">Групп пока нет. Создайте первую группу.</p>)}
    {leaving && <ConfirmDialog title="Покинуть группу?"
      message={<>Чтобы снова увидеть участников и рейтинг группы «<bdi>{leaving.name}</bdi>», потребуется вступить в неё заново.</>}
      cancelLabel="Отмена" acceptLabel="Покинуть" onCancel={() => setLeaving(null)}
      onAccept={() => { setLeaving(null); onChange(leaving); }} />}
  </section>;
}

function MemberResults({ groupId, ranking, period }) {
  const load = useCallback(signal => ranking ? getRanking(groupId, period, signal) : listMembers(groupId, signal),
    [groupId, ranking, period]);
  const result = useApiRead(load);
  if (result.error?.status === 404) {
    return <p role="alert" className="notice error">Доступ к группе закрыт. Обновите список групп.</p>;
  }
  if (result.status !== "ready") return <ReadStatus result={result} />;
  if (!ranking) {
    return <ul className="friend-list" aria-label="Участники">
      {result.data.map(person => <li key={person.id}><bdi>{displayName(person)}</bdi></li>)}
    </ul>;
  }
  return <div className="table-wrap">
    <table className="progress-table group-ranking" aria-label="Рейтинг">
      <thead><tr><th>Место</th><th>Участник</th><th>Тренировок</th></tr></thead>
      <tbody>{result.data.map(row => <tr key={row.user.id}>
        <td>{row.place}</td><td><bdi>{displayName(row.user)}</bdi></td><td>{row.workout_count}</td>
      </tr>)}</tbody>
    </table>
  </div>;
}

function GroupDetails({ group }) {
  const [ranking, setRanking] = useState(false);
  const [period, setPeriod] = useState({ date_from: "", date_to: "" });
  if (!group?.joined) return null;
  return <section className="panel group-details" aria-labelledby="selected-group">
    <h2 id="selected-group"><bdi>{group.name}</bdi></h2>
    <div className="button-row group-switch">
      <button type="button" aria-pressed={!ranking} className={ranking ? "secondary" : ""}
        onClick={() => setRanking(false)}>Участники</button>
      <button type="button" aria-pressed={ranking} className={ranking ? "" : "secondary"}
        onClick={() => setRanking(true)}>Рейтинг</button>
    </div>
    {ranking && <>
      <ChartPeriod weekly label="Период" period={period} onApply={setPeriod} />
      <p className="muted">
        {import.meta.env.GYMTRACKER_FRIENDS && import.meta.env.GYMTRACKER_PRIVACY
          ? "В рейтинге видны ваши тренировки и результаты друзей, открывших статистику."
          : "В этом режиме доступны только ваши результаты."}
      </p>
    </>}
    <MemberResults groupId={group.id} ranking={ranking} period={period} />
  </section>;
}

export default function GroupsPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { withSession } = useSession();
  const { setSaving } = useOutletContext();
  const groups = useApiRead(listGroups);
  const selected = groups.data?.find(group => String(group.id) === id);
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [problem, setProblem] = useState("");

  function clearFeedback() {
    setNotice("");
    setProblem("");
  }

  function choose(groupId) {
    clearFeedback();
    // The URL controls the radio input. Apply it in the same click event.
    if (String(groupId) !== id) navigate("/app/groups/" + groupId, { flushSync: true });
  }

  async function change(operation, message) {
    if (pending.current) return false;
    pending.current = true;
    setSaving(true);
    setBusy(true);
    clearFeedback();
    try {
      const result = await withSession(operation);
      setNotice(message);
      return result;
    } catch (error) {
      setProblem(error.message + " Проверьте список групп перед повторной попыткой.");
      return null;
    } finally {
      // A lost response can follow a successful commit. Read membership again before another write.
      groups.retry();
      setSaving(false);
      setBusy(false);
      pending.current = false;
    }
  }

  async function create(name) {
    const group = await change(token => createGroup(name, token), "Группа создана. Вы в числе участников.");
    if (group) navigate("/app/groups/" + group.id);
    return group;
  }

  function changeMembership(group) {
    if (group.joined) return change(token => leaveGroup(group.id, token), "Вы покинули группу.");
    return change(token => joinGroup(group.id, token), "Вы вступили в группу.");
  }

  return <div className="groups-page">
    <div className="section-title page-heading">
      <h1>Группы</h1>
      <button type="button" className="secondary" disabled={busy}
        onClick={() => { clearFeedback(); groups.retry(); }}>Обновить</button>
    </div>
    <NewGroup busy={busy || groups.status !== "ready"} onCreate={create} />
    {notice && <p className="notice" role="status">{notice}</p>}
    {problem && <p className="notice error" role="alert">{problem}</p>}
    {id && groups.status === "ready" && !selected && <p role="alert" className="notice error">Группа не найдена.</p>}
    <GroupCatalogue groups={groups} selected={selected} busy={busy} onSelect={choose} onChange={changeMembership} />
    {(groups.status === "loading" || selected?.joined) && <GroupDetails key={id} group={selected} />}
  </div>;
}
