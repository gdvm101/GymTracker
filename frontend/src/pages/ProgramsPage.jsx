import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { listPrograms } from "../api/programsApi.js";
import useApiRead from "../api/useApiRead.js";
import DeleteProgramButton from "../components/DeleteProgramButton.jsx";
import ReadStatus from "../components/ReadStatus.jsx";

const canDelete = import.meta.env.GYMTRACKER_PROGRAM_DELETE;

function RemovalNotice({ removal, programs }) {
  const { program, confirmed } = removal;
  if (programs.some(row => row.id === program.id)) {
    return <p role="alert" className="notice error">Не удалось удалить программу. Она осталась в списке.</p>;
  }
  return <p role="status" className="notice program-notice">
    {confirmed ? `Программа «${program.name}» удалена.` : `Программы «${program.name}» уже нет в списке.`}
  </p>;
}

export default function ProgramsPage() {
  const { state } = useLocation();
  const navigate = useNavigate();
  const result = useApiRead(listPrograms);
  const [selectedId, select] = useState(state?.savedId ?? null);
  const [removal, setRemoval] = useState(null);
  const programs = result.data ?? [];
  const showSaved = programs.some(row => row.id === state?.savedId);
  const selected = programs.find(row => row.id === selectedId);

  function choose(id) {
    setRemoval(null);
    select(id);
  }

  function refreshAfterDelete(program, confirmed) {
    setRemoval({ program, confirmed });
    select(null);
    if (state?.savedId) navigate("/app/programs", { replace: true });
    result.retry();
  }

  return <>
    <div className="section-title page-heading">
      <h1>Мои программы</h1>
      <Link className="button" to="/app/programs/new">+ Новая программа</Link>
    </div>
    {showSaved && <p className="notice" role="status">Программа сохранена.</p>}
    {canDelete && removal && result.status === "ready" &&
      <RemovalNotice removal={removal} programs={programs} />}
    <section className="panel">
      <h2>Список программ</h2>
      <ReadStatus result={result} />
      {result.status === "ready" && (programs.length ? <>
        <div className="table-wrap"><table className="plans-table" aria-label="Мои программы">
          <thead><tr><th>Программа</th><th>Упражнений</th></tr></thead>
          <tbody>{programs.map(row => <tr key={row.id} data-selected={row.id === selectedId}
            onClick={() => choose(row.id)}>
            <td><label className="radio-name"><input name="selected-program" type="radio" checked={selectedId === row.id}
              onChange={() => choose(row.id)} />{row.name}</label></td>
            <td>{row.exercise_count}</td>
          </tr>)}</tbody>
        </table></div>
        <div className="button-row list-actions">
          <button type="button" disabled={!selected} onClick={() => navigate("/app/programs/" + selected.id)}>Открыть</button>
          <button type="button" className="secondary" disabled={!selected}
            onClick={() => navigate("/app/programs/" + selected.id + "/edit")}>Изменить</button>
          {canDelete && <DeleteProgramButton program={selected} onRefresh={refreshAfterDelete} />}
        </div>
        {canDelete && <p className="muted program-hint">Сохранённые тренировки остаются в истории после удаления программы.</p>}
      </> : <p className="empty">У вас пока нет программ. Выберите «+ Новая программа», чтобы составить первый план.</p>)}
    </section>
  </>;
}
