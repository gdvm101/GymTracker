import { useId, useState } from "react";
import { listExercises } from "../api/exercisesApi.js";
import useApiRead from "../api/useApiRead.js";
import ReadStatus from "./ReadStatus.jsx";

export default function ExerciseCatalogue({ onChoose, onCancel }) {
  const result = useApiRead(listExercises);
  const [selectedId, setSelectedId] = useState(null);
  const group = useId();
  const items = result.data?.items ?? [];
  const selected = items.find(item => item.id === selectedId);
  return <>
    <ReadStatus result={result} />
    {result.status === "ready" && (items.length ? <div className="table-wrap">
      <table className="catalogue-table" aria-label="Справочник упражнений">
        <thead><tr><th>Упражнение</th><th>Описание</th><th>Тип нагрузки</th></tr></thead>
        <tbody>{items.map(item => <tr key={item.id} data-selected={item.id === selectedId}
          onClick={() => setSelectedId(item.id)}>
          <td><label className="radio-name"><input type="radio" name={group} checked={selectedId === item.id}
            onChange={() => setSelectedId(item.id)} />{item.name}</label></td>
          <td className="exercise-description">{item.description || "—"}</td>
          <td className="load-type">{item.load_type === "bodyweight" ? "Собственный вес" : "Внешний вес"}</td>
        </tr>)}</tbody>
      </table></div> : <p className="empty">Справочник пока пуст.</p>)}
    {onChoose && <div className="button-row dialog-actions">
      <button type="button" className="secondary" onClick={onCancel}>Отмена</button>
      <button type="button" disabled={!selected} onClick={() => onChoose(selected)}>Выбрать</button>
    </div>}
  </>;
}
