import { useState } from "react";
import { listExercises } from "../api/exercisesApi.js";
import useApiRead from "../api/useApiRead.js";
import ExerciseEditor from "./ExerciseEditor.jsx";
import ReadStatus from "./ReadStatus.jsx";

export default function AdminExercises({ disabled }) {
  const catalogue = useApiRead(listExercises);
  const [search, setSearch] = useState("");
  const [editor, setEditor] = useState(null);
  const [notice, setNotice] = useState("");
  const items = catalogue.data?.items ?? [];
  const query = search.trim().toLowerCase();
  const matches = item => item.name.toLowerCase().includes(query);
  const visible = items.filter(matches);

  function openEditor(exercise) {
    setNotice("");
    setEditor({ exercise });
  }

  function saved(row) {
    const action = editor.exercise ? "изменено" : "добавлено";
    setNotice("Упражнение «" + row.name + "» " + action + ".");
    if (!matches(row)) setSearch("");
    setEditor(null);
    catalogue.retry();
  }

  return <section className="panel admin-exercises" aria-labelledby="admin-exercises-title">
    <h2 id="admin-exercises-title">Справочник упражнений</h2>
    <div className="catalogue-actions">
      <input type="search" aria-label="Поиск упражнения" placeholder="Поиск упражнения" value={search}
        onChange={event => { setSearch(event.target.value); setNotice(""); }} />
      <button type="button" disabled={disabled || catalogue.status !== "ready"}
        onClick={() => openEditor(null)}>+ Добавить упражнение</button>
    </div>
    {notice && <p className="notice" role="status">{notice}</p>}
    <ReadStatus result={catalogue} />
    {catalogue.status === "ready" && (visible.length
      ? <div className="table-wrap admin-catalogue-scroll">
        <table className="admin-table admin-catalogue" aria-label="Справочник упражнений">
          <thead><tr>
            <th scope="col">Упражнение</th><th scope="col">Описание</th><th scope="col">Действие</th>
          </tr></thead>
          <tbody>{visible.map(item => <tr key={item.id}>
            <th scope="row">{item.name}
              <span className="admin-detail">{item.load_type === "bodyweight" ? "Собственный вес" : "Внешний вес"}</span>
            </th>
            <td className="exercise-description">{item.description || "—"}</td>
            <td><button type="button" className="secondary" disabled={disabled}
              onClick={() => openEditor(item)}>Изменить</button></td>
          </tr>)}</tbody>
        </table>
      </div>
      : <p className="empty">{items.length ? "Упражнения не найдены." : "Справочник пока пуст."}</p>)}
    {editor && <ExerciseEditor exercise={editor.exercise} catalogue={items}
      onClose={() => setEditor(null)} onSaved={saved} />}
  </section>;
}
