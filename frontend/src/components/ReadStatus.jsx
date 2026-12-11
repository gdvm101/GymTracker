export default function ReadStatus({ result }) {
  if (result.status === "loading") return <p className="muted" role="status">Загружаем…</p>;
  if (result.status === "error") return <div>
    <p className="notice error" role="alert">{result.error.message}</p>
    <button type="button" className="secondary" onClick={result.retry}>Повторить</button>
  </div>;
  return null;
}
