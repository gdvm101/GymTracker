import { Link } from "react-router-dom";

export default function Brand({ to = "/" }) {
  return <Link className="brand" to={to} aria-label="GymTracker, главная">
    <span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>GymTracker
  </Link>;
}
