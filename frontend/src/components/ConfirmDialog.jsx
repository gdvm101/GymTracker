import { useEffect, useRef } from "react";

export default function ConfirmDialog({ title, message, cancelLabel, acceptLabel, onCancel, onAccept }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return <dialog ref={ref} aria-labelledby="confirm-title"
    onCancel={event => { event.preventDefault(); onCancel(); }}>
    <h2 id="confirm-title">{title}</h2>
    <p>{message}</p>
    <div className="button-row">
      <button autoFocus className="secondary" onClick={onCancel}>{cancelLabel}</button>
      <button onClick={onAccept}>{acceptLabel}</button>
    </div>
  </dialog>;
}
