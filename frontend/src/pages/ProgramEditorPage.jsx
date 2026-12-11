import { useCallback } from "react";
import { Link, useParams } from "react-router-dom";
import { getProgram } from "../api/programsApi.js";
import useApiRead from "../api/useApiRead.js";
import ProgramEditorForm from "../components/ProgramEditorForm.jsx";
import ReadStatus from "../components/ReadStatus.jsx";

function ProgramView({ program }) {
  return <section className="panel program-view">
    <h2>{program.name}</h2>
    {program.exercises.length ? <div className="table-wrap">
      <table className="plan-view" aria-label="Упражнения программы">
        <thead><tr><th>№</th><th>Упражнение</th><th>Подходы</th><th>Повторения</th></tr></thead>
        <tbody>{program.exercises.map(row => <tr key={row.id}>
          <td>{row.position}</td><td>{row.name}</td><td>{row.planned_sets}</td><td>{row.planned_reps}</td>
        </tr>)}</tbody>
      </table>
    </div> : <p className="empty">В программе пока нет упражнений.</p>}
    <div className="button-row list-actions">
      <Link className="button" to={"/app/programs/" + program.id + "/edit"}>Изменить</Link>
      <Link className="button secondary" to="/app/programs">К программам</Link>
    </div>
  </section>;
}

function ExistingProgram({ id, mode }) {
  const load = useCallback(signal => getProgram(id, signal), [id]);
  const result = useApiRead(load);
  if (result.status === "ready") return mode === "view"
    ? <ProgramView program={result.data} /> : <ProgramEditorForm program={result.data} />;
  return <div className="panel">
    {result.error?.status === 404 ? <p role="alert">Запись не найдена.</p> : <ReadStatus result={result} />}
    <Link to="/app/programs">К программам</Link>
  </div>;
}

export default function ProgramEditorPage({ mode }) {
  const { id } = useParams();
  return <>
    <div className="section-title">
      <h1>{mode === "view" ? "Просмотр программы" : "Редактор программы"}</h1>
      {mode !== "view" && <p>Сохранение программы не создаёт тренировку.</p>}
    </div>
    {mode === "new" ? <ProgramEditorForm key="new" program={null} />
      : /^\d+$/.test(id) ? <ExistingProgram key={id + mode} id={id} mode={mode} />
      : <div className="panel"><p role="alert">Запись не найдена.</p><Link to="/app/programs">К программам</Link></div>}
  </>;
}
