import { useLocation } from "react-router-dom";
import { useSession } from "../app/SessionProvider.jsx";
import AccountForm from "../components/AccountForm.jsx";

export default function LoginPage() {
  const { signIn, message } = useSession();
  const { state } = useLocation();
  return <AccountForm onSubmit={signIn} initialEmail={state?.email}
    notice={state?.registered ? "Аккаунт создан. Теперь войдите." : message} />;
}
