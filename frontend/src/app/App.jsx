import { createBrowserRouter, Link, Outlet, RouterProvider } from "react-router-dom";
import { SessionProvider } from "./SessionProvider.jsx";
import ProtectedRoute from "./ProtectedRoute.jsx";
import AppLayout from "../components/AppLayout.jsx";
import GuestLayout from "../components/GuestLayout.jsx";
import GuestPage from "../pages/GuestPage.jsx";
import LoginPage from "../pages/LoginPage.jsx";
import RegistrationPage from "../pages/RegistrationPage.jsx";
import DashboardPage from "../pages/DashboardPage.jsx";
import ProfilePage from "../pages/ProfilePage.jsx";
import StatusPage from "../pages/StatusPage.jsx";

function MissingPage({ to }) {
  return <div className="panel missing"><h1>Страница не найдена</h1><Link to={to}>На главную</Link></div>;
}

const router = createBrowserRouter([{
  element: <SessionProvider><Outlet /></SessionProvider>,
  children: [
    { element: <GuestLayout />, children: [
      { path: "status", element: <StatusPage /> },
      { element: <ProtectedRoute area="public" />, children: [
        { index: true, element: <GuestPage /> },
        { path: "login", element: <LoginPage /> },
        { path: "register", element: <RegistrationPage /> },
      ] },
    ] },
    { path: "app", element: <ProtectedRoute area="private" />, children: [
      { element: <AppLayout />, children: [
        { index: true, element: <DashboardPage /> },
        { path: "profile", element: <ProfilePage /> },
        { path: "*", element: <MissingPage to="/app" /> },
      ] },
    ] },
    { path: "*", element: <MissingPage to="/" /> },
  ],
}]);

export default function App() {
  return <RouterProvider router={router} />;
}
