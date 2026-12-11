import { Link, Outlet } from "react-router-dom";
import Brand from "./Brand.jsx";

export default function GuestLayout() {
  return <div className="shell">
    <header className="topbar">
      <div className="container topbar-inner">
        <Brand />
        <span className="product">Тренировки и прогресс в одном месте</span>
        <nav className="header-actions" aria-label="Вход и регистрация">
          <Link className="button secondary" to="/login">Войти</Link>
          <Link className="button" to="/register">Регистрация</Link>
        </nav>
      </div>
    </header>
    <Outlet />
    <footer className="container footer"><span>Учебный проект ПетрГУ</span><Link to="/status">Состояние подключения</Link></footer>
  </div>;
}
