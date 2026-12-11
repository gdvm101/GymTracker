import { useId } from "react";

export default function FormField({ label, error, hint, multiline = false, ...props }) {
  const id = useId();
  const Input = multiline ? "textarea" : "input";
  return <div className="field">
    <label htmlFor={id}>{label}</label>
    <Input {...props} id={id} aria-invalid={!!error}
      aria-describedby={error || hint ? id + "-note" : undefined} />
    {error ? <small id={id + "-note"} className="field-error" role="alert">{error}</small>
      : hint && <small id={id + "-note"}>{hint}</small>}
  </div>;
}
