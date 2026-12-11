import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { listPrograms } from "../api/programsApi.js";
import useApiRead from "../api/useApiRead.js";
import ReadStatus from "../components/ReadStatus.jsx";

export default function ProgramsPage() {
  const { state } = useLocation();
  const navigate = useNavigate();
  const result = useApiRead(listPrograms);
  const [selectedId, select] = useState(state?.savedId ?? null);
  const programs = result.data ?? [];
  const selected = programs.find(row => row.id === selectedId);
  return <>
    <div className="section-title page-heading">
      <h1>Мои программы</h1>
      <Link className="button" to="/app/programs/new">+ Новая программа</Link>
    </div>
    {state?.savedId && <p className="notice" role="status">Программа сохранена.</p>}
    <section className="panel">
      <h2>Список программ</h2>
      <ReadStatus result={result} />
      {result.status === "ready" && (programs.length ? <>
        <div className="table-wrap"><table className="plans-table" aria-label="Мои программы">
          <thead><tr><th>Программа</th><th>Упражнений</th></tr></thead>
          <tbody>{programs.map(row => <tr key={row.id} data-selected={row.id === selectedId}
            onClick={() => select(row.id)}>
            <td><label className="radio-name"><input name="selected-program" type="radio" checked={selectedId === row.id}
              onChange={() => select(row.id)} />{row.name}</label></td>
            <td>{row.exercise_count}</td>
          </tr>)}</tbody>
        </table></div>
        <div className="button-row list-actions">
          <button type="button" disabled={!selected} onClick={() => navigate("/app/programs/" + selected.id)}>Открыть</button>
          <button type="button" className="secondary" disabled={!selected}
            onClick={() => navigate("/app/programs/" + selected.id + "/edit")}>Изменить</button>
        </div>
      </> : <p className="empty">У вас пока нет программ. Выберите «+ Новая программа», чтобы составить первый план.</p>)}
    </section>
  </>;
}
