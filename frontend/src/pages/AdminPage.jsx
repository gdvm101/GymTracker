import { useState } from "react";
import { useOutletContext } from "react-router-dom";
import { authApi } from "../api/authApi.js";
import AccountForm from "../components/AccountForm.jsx";
import { listUsers, setUserStatus } from "../api/adminApi.js";
import { useSession } from "../app/SessionProvider.jsx";
import AdminExercises from "../components/AdminExercises.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";

function actionLabel(account) {
  return account.is_blocked ? "Разблокировать" : "Заблокировать";
}

function AccountTable({ accounts, currentId, busy, onSelect }) {
  if (!accounts.length) return <p className="empty">Список пользователей пуст.</p>;
  return <table className="admin-table accounts-table" aria-label="Пользователи">
    <thead><tr>
      <th scope="col">Учётная запись</th>
      <th scope="col">Статус</th>
      <th scope="col">Действие</th>
    </tr></thead>
    <tbody>{accounts.map(account => <tr key={account.id}>
      <th scope="row">
        <bdi>{account.email}</bdi>
        <span className="admin-detail">{account.role === "admin" ? "Администратор" : "Пользователь"}</span>
      </th>
      <td><span className={account.is_blocked ? "account-status blocked" : "account-status"}>
        {account.is_blocked ? "Заблокирован" : "Активен"}
      </span></td>
      <td>{account.id === currentId
        ? <span className="muted">Ваш аккаунт</span>
        : <button type="button" className="secondary" disabled={busy} onClick={() => onSelect(account)}>
          {actionLabel(account)}
        </button>}
      </td>
    </tr>)}</tbody>
  </table>;
}

export default function AdminPage() {
  const { user, withSession, refresh } = useSession();
  const { setSaving } = useOutletContext();
  const [adding, setAdding] = useState(false);
  const [accounts, setAccounts] = useState(null);
  const [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [problem, setProblem] = useState("");

  async function loadAccounts() {
    const rows = await withSession(() => listUsers());
    setAccounts(rows);
    return rows;
  }

  function readFailed(error) {
    setAccounts(null);
    setProblem(error.message);
    if (error.code === "FORBIDDEN") refresh();
  }

  async function openList() {
    setBusy(true);
    setNotice("");
    setProblem("");
    try {
      await loadAccounts();
    } catch (error) {
      readFailed(error);
    } finally {
      setBusy(false);
    }
  }

  async function addAccount(credentials) {
    setBusy(true);
    setSaving(true);
    setProblem("");
    setNotice("");
    try {
      const account = await authApi.register(credentials);
      setAdding(false);
      setNotice("Создан пользователь " + account.email + ".");
      try {
        await loadAccounts();
      } catch (error) {
        readFailed(error);
      }
    } finally {
      setBusy(false);
      setSaving(false);
    }
  }

  function toggleAdding() {
    setNotice("");
    setProblem("");
    setAdding(value => !value);
  }

  async function confirmStatus() {
    if (busy || !selected) return;
    const { id, email } = selected;
    const blocked = !selected.is_blocked;
    const success = "Аккаунт " + email + (blocked ? " заблокирован." : " разблокирован.");
    setSelected(null);
    setBusy(true);
    setSaving(true);
    setNotice("");
    setProblem("");
    try {
      const updated = await withSession(token => setUserStatus(id, blocked, token));
      setAccounts(previous => previous.map(row => row.id === id ? updated : row));
      setNotice(success);
    } catch (error) {
      if (error.code === "FORBIDDEN") {
        readFailed(error);
      } else if (error.status === 401 || error.code === "ACCOUNT_BLOCKED" || error.code === "CSRF_FAILED") {
        setProblem(error.message);
      } else {
        // A lost response can follow a committed change. Never repeat the PATCH automatically.
        try {
          const current = (await loadAccounts()).find(row => row.id === id);
          if (!current) setProblem("Аккаунт больше недоступен.");
          else if (current.is_blocked === blocked) setNotice(success);
          else setProblem("Статус не изменился. Проверьте запись и повторите действие.");
        } catch (readError) {
          readFailed(readError);
        }
      }
    } finally {
      setBusy(false);
      setSaving(false);
    }
  }

  return <>
    <div className="section-title admin-title"><h1>Администрирование</h1></div>
    <AdminExercises disabled={busy} />
    <section className="panel admin-users" aria-labelledby="accounts-title" aria-busy={busy}>
      <div className="accounts-header">
        <h2 id="accounts-title">Пользователи</h2>
        <div className="button-row">
          {!adding && <button type="button" className="secondary" onClick={openList} disabled={busy}>
            {accounts ? "Обновить список" : problem ? "Повторить" : "Открыть список"}
          </button>}
          <button type="button" onClick={toggleAdding} disabled={busy} aria-expanded={adding}
            className={adding ? "secondary" : ""}>
            {adding ? "Отмена" : "Добавить пользователя"}
          </button>
        </div>
      </div>
      {adding && <div className="create-account">
        <AccountForm registration embedded onSubmit={addAccount} />
      </div>}
      {busy && !adding && <p className="muted" role="status">Обновляем список…</p>}
      {problem && <p role="alert" className="notice error">{problem}</p>}
      {notice && <p role="status" className="notice">{notice}</p>}
      {accounts && !adding && <AccountTable accounts={accounts} currentId={user.id} busy={busy} onSelect={setSelected} />}
      {selected && <ConfirmDialog title={actionLabel(selected) + " аккаунт?"}
        message={<><strong><bdi>{selected.email}</bdi></strong><br />{selected.is_blocked
          ? "Пользователь сможет войти заново."
          : "Все сеансы завершатся. Пользователь потеряет доступ до разблокировки."}</>}
        cancelLabel="Отмена" acceptLabel={actionLabel(selected)}
        onCancel={() => setSelected(null)} onAccept={confirmStatus} />}
    </section>
  </>;
}
