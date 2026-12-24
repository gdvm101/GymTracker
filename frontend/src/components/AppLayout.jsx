import { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useBlocker, useLocation, useMatch } from "react-router-dom";
import { useSession } from "../app/SessionProvider.jsx";
import Brand from "./Brand.jsx";
import ConfirmDialog from "./ConfirmDialog.jsx";

export default function AppLayout() {
  const { user, signOut } = useSession();
  const { pathname, hash } = useLocation();
  const creatingWorkout = useMatch("/app/workouts/new");
  const [menuOpen, setMenuOpen] = useState(false);
  const [dirty, showDirty] = useState(false);
  const [saving, showSaving] = useState(false);
  const edit = useRef({ dirty: false, saving: false });
  const workoutReceipt = useRef(null);
  const setDirty = useCallback(value => { edit.current.dirty = value; showDirty(value); }, []);
  const setSaving = useCallback(value => { edit.current.saving = value; showSaving(value); }, []);
  const [logoutDialog, setLogoutDialog] = useState(false);
  const [logoutBusy, setLogoutBusy] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  const menuButton = useRef(null);
  const blocker = useBlocker(({ currentLocation, nextLocation }) =>
    (edit.current.dirty || edit.current.saving) && currentLocation.pathname !== nextLocation.pathname);

  useEffect(() => { setMenuOpen(false); }, [pathname]);
  useEffect(() => {
    if (hash !== "#profile-achievements" && hash !== "#incoming-title") return;
    const heading = document.getElementById(hash.slice(1));
    heading?.focus({ preventScroll: true });
    heading?.scrollIntoView({ block: "start" });
  }, [pathname, hash]);
  useEffect(() => {
    if (!menuOpen) return;
    function escape(event) {
      if (event.key === "Escape") {
        setMenuOpen(false);
        menuButton.current?.focus();
      }
    }
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [menuOpen]);
  useEffect(() => {
    if (!dirty && !saving) return;
    const warn = event => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty, saving]);

  async function logout() {
    setLogoutDialog(false);
    setLogoutBusy(true);
    setLogoutError("");
    try {
      await signOut();
    } catch (error) {
      setLogoutError(error.message);
      setLogoutBusy(false);
    }
  }
  function askLogout() {
    if (dirty) setLogoutDialog(true);
    else logout();
  }

  return <div className="shell">
    <header className="topbar">
      <div className="container topbar-inner">
        <Brand to="/app" /><span className="product">Тренировочный дневник</span>
        <div className="header-actions">
          <span className="account-name" title={user.email}>{user.name || user.email}</span>
          <button type="button" className="secondary" disabled={saving || logoutBusy} onClick={askLogout}>
            {logoutBusy ? "Выходим…" : "Выйти"}
          </button>
          <button type="button" ref={menuButton} className="menu-toggle secondary" aria-controls="personal-nav"
            aria-expanded={menuOpen} onClick={() => setMenuOpen(open => !open)}>Меню</button>
        </div>
      </div>
    </header>
    <div className="container private-grid">
      <nav id="personal-nav" className={"side-nav " + (menuOpen ? "open" : "")} aria-label="Личный кабинет">
        <NavLink end to="/app" onClick={() => setMenuOpen(false)}>Главная</NavLink>
        <NavLink to="/app/profile" onClick={() => setMenuOpen(false)}>Профиль</NavLink>
        <NavLink to="/app/exercises" onClick={() => setMenuOpen(false)}>Упражнения</NavLink>
        <NavLink to="/app/programs" onClick={() => setMenuOpen(false)}>Программы</NavLink>
        <NavLink end to="/app/workouts/new" onClick={() => setMenuOpen(false)}>Тренировка</NavLink>
        <NavLink end={Boolean(creatingWorkout)} to="/app/workouts" onClick={() => setMenuOpen(false)}>История</NavLink>
        <NavLink to="/app/stats" onClick={() => setMenuOpen(false)}>Статистика</NavLink>
        {import.meta.env.GYMTRACKER_WEIGHT_HISTORY &&
          <NavLink to="/app/body-weight" onClick={() => setMenuOpen(false)}>Измерения</NavLink>}
        {import.meta.env.GYMTRACKER_FRIENDS &&
          <NavLink to="/app/friends" onClick={() => setMenuOpen(false)}>Друзья</NavLink>}
        {import.meta.env.GYMTRACKER_ADMIN && user.role === "admin" &&
          <NavLink to="/app/admin" onClick={() => setMenuOpen(false)}>Администратор</NavLink>}
        {import.meta.env.GYMTRACKER_GROUPS &&
          <NavLink to="/app/groups" onClick={() => setMenuOpen(false)}>Группы</NavLink>}
        {import.meta.env.GYMTRACKER_AI &&
          <NavLink to="/app/assistant" onClick={() => setMenuOpen(false)}>AI-помощник</NavLink>}
        {import.meta.env.GYMTRACKER_NOTIFICATIONS &&
          <NavLink to="/app/notifications" onClick={() => setMenuOpen(false)}>Уведомления</NavLink>}
      </nav>
      <main className="workspace">
        {logoutError && <div className="notice error" role="alert">{logoutError} <button className="text-action" onClick={askLogout}>Повторить выход</button></div>}
        <Outlet context={{ setDirty, setSaving, workoutReceipt }} />
      </main>
    </div>
    {logoutDialog && <ConfirmDialog title="Уйти без сохранения?" message="При выходе вы потеряете несохранённые изменения."
      cancelLabel="Остаться" acceptLabel="Уйти" onCancel={() => setLogoutDialog(false)} onAccept={logout} />}
    {blocker.state === "blocked" && <ConfirmDialog
      title={saving ? "Идёт сохранение" : "Уйти без сохранения?"}
      message={saving ? "Дождитесь ответа сервера." : "У вас есть несохранённые изменения."}
      cancelLabel="Остаться" acceptLabel={saving ? "Дождаться" : "Уйти"} onCancel={() => blocker.reset()}
      onAccept={() => saving ? blocker.reset() : blocker.proceed()} />}
  </div>;
}
