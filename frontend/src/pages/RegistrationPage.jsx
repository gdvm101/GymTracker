import { useNavigate } from "react-router-dom";
import { authApi } from "../api/authApi.js";
import AccountForm from "../components/AccountForm.jsx";

export default function RegistrationPage() {
  const navigate = useNavigate();
  async function register(credentials) {
    const user = await authApi.register(credentials);
    navigate("/login", { replace: true, state: { registered: true, email: user.email } });
  }
  return <AccountForm registration onSubmit={register} />;
}
