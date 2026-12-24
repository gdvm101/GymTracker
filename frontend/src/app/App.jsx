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
import ExercisesPage from "../pages/ExercisesPage.jsx";
import ProgramsPage from "../pages/ProgramsPage.jsx";
import ProgramEditorPage from "../pages/ProgramEditorPage.jsx";
import WorkoutNewPage from "../pages/WorkoutNewPage.jsx";
import WorkoutHistoryPage from "../pages/WorkoutHistoryPage.jsx";
import WorkoutDetailsPage from "../pages/WorkoutDetailsPage.jsx";
import StatisticsPage from "../pages/StatisticsPage.jsx";
import WeightHistoryPage from "../pages/WeightHistoryPage.jsx";
import FriendsPage from "../pages/FriendsPage.jsx";
import GroupsPage from "../pages/GroupsPage.jsx";
import AiPage from "../pages/AiPage.jsx";
import NotificationsPage from "../pages/NotificationsPage.jsx";
import AdminPage from "../pages/AdminPage.jsx";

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
        { path: "exercises", element: <ExercisesPage /> },
        { path: "programs", element: <ProgramsPage /> },
        { path: "programs/new", element: <ProgramEditorPage mode="new" /> },
        { path: "programs/:id", element: <ProgramEditorPage mode="view" /> },
        { path: "programs/:id/edit", element: <ProgramEditorPage mode="edit" /> },
        { path: "workouts/new", element: <WorkoutNewPage /> },
        { path: "workouts", element: <WorkoutHistoryPage /> },
        { path: "workouts/:id", element: <WorkoutDetailsPage /> },
        ...(import.meta.env.GYMTRACKER_WORKOUT_EDIT ? [{ path: "workouts/:id/edit", element: <WorkoutDetailsPage edit /> }] : []),
        { path: "stats", element: <StatisticsPage /> },
        ...(import.meta.env.GYMTRACKER_WEIGHT_HISTORY ? [{ path: "body-weight", element: <WeightHistoryPage /> }] : []),
        ...(import.meta.env.GYMTRACKER_FRIENDS ? [{ path: "friends", element: <FriendsPage /> }] : []),
        ...(import.meta.env.GYMTRACKER_GROUPS ? [{ path: "groups/:id?", element: <GroupsPage /> }] : []),
        ...(import.meta.env.GYMTRACKER_AI ? [{ path: "assistant", element: <AiPage /> }] : []),
        ...(import.meta.env.GYMTRACKER_NOTIFICATIONS ? [{ path: "notifications", element: <NotificationsPage /> }] : []),
        ...(import.meta.env.GYMTRACKER_ADMIN ? [{ path: "admin", element: <AdminPage /> }] : []),
        { path: "*", element: <MissingPage to="/app" /> },
      ] },
    ] },
    { path: "*", element: <MissingPage to="/" /> },
  ],
}]);

export default function App() {
  return <RouterProvider router={router} />;
}
