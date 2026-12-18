import { Navigate, Outlet, useLocation, useMatch } from "react-router-dom";
import { useSession } from "./SessionProvider.jsx";
import { resolveRoute } from "./routes.jsx";

export default function ProtectedRoute({ area }) {
  const session = useSession();
  const location = useLocation();
  // Match encoded paths the same way as the router that renders the page.
  const path = useMatch("/app/admin")?.pattern.path ?? location.pathname;
  const result = resolveRoute(path, session, (import.meta.env.VITE_FEATURES ?? "").split(","), area);
  if (result.startsWith("/")) {
    const explicitLogout = result === "/login" && session.logoutLocationKey === location.key;
    return <Navigate to={explicitLogout ? "/" : result} replace />;
  }
  if (result === "allow") return <Outlet />;
  return (
    <main className="gate">
      <div className="panel">
        {result === "error" ? <>
          <h1>Не удалось проверить сеанс</h1>
          <p role="alert">{session.message}</p>
          <button type="button" onClick={session.refresh}>Повторить</button>
        </> : result === "forbidden" ? <>
          <h1>Нет доступа</h1><a href="/app">На главную</a>
        </> : <p role="status">Проверяем сеанс…</p>}
      </div>
    </main>
  );
}
