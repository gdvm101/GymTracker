import { useCallback, useId, useRef, useState } from "react";
import { getExercise, listExercises } from "../api/exercisesApi.js";
import useApiRead from "../api/useApiRead.js";
import ReadStatus from "./ReadStatus.jsx";
import useModalDialog from "./useModalDialog.js";

function loadLabel(item) {
  return item.load_type === "bodyweight" ? "Собственный вес" : "Внешний вес";
}

function ExerciseDetails({ exercise, onClose }) {
  const dialog = useModalDialog();
  const title = useId();
  const load = useCallback(signal => getExercise(exercise.id, signal), [exercise.id]);
  const result = useApiRead(load);
  const item = result.data;
  const missing = result.error?.status === 404;

  function close() {
    const changed = item && (item.name !== exercise.name || item.description !== exercise.description ||
      item.load_type !== exercise.load_type);
    onClose(missing || changed);
  }

  return <dialog className="exercise-details" ref={dialog} aria-labelledby={title}
    onCancel={event => {
      event.preventDefault();
      event.stopPropagation();
      close();
    }}>
    <h2 id={title}>{item?.name ?? "Карточка упражнения"}</h2>
    {missing ? <p role="alert">Упражнение не найдено.</p> : <ReadStatus result={result} />}
    {item && <dl>
      <dt>Тип нагрузки</dt>
      <dd>{loadLabel(item)}</dd>
      <dt>Описание</dt>
      <dd>{item.description?.trim() ? item.description : "Описание пока не добавлено."}</dd>
    </dl>}
    <div className="button-row dialog-actions">
      <button type="button" onClick={close}>Закрыть</button>
    </div>
  </dialog>;
}

export default function ExerciseCatalogue({ onChoose, onCancel }) {
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const searchInput = useRef(null);
  const query = search.trim();
  const load = useCallback(signal => listExercises(signal, query), [query]);
  const result = useApiRead(load, query ? 200 : 0);
  const group = useId();
  const items = result.data?.items ?? [];
  const selected = items.find(item => item.id === selectedId);

  function changeSearch(value) {
    setSearch(value);
    setSelectedId(null);
  }

  function handleSearchKey(event) {
    // Inside the picker Escape dismisses the dialog even when the search box has text.
    if (event.key === "Escape" && onCancel && !event.nativeEvent.isComposing) {
      event.preventDefault();
      onCancel();
    }
  }

  function closeDetails(refresh) {
    setDetailsOpen(false);
    if (refresh) result.retry();
  }

  return <>
    {import.meta.env.GYMTRACKER_EXERCISE_SEARCH && <div className="exercise-search">
      <input type="search" ref={searchInput} aria-label="Поиск по названию" placeholder="Поиск по названию…"
        value={search} onChange={event => changeSearch(event.target.value)} onKeyDown={handleSearchKey} />
      {search && <button type="button" aria-label="Очистить поиск" title="Очистить поиск"
        onClick={() => { changeSearch(""); searchInput.current.focus(); }}>×</button>}
    </div>}
    <ReadStatus result={result} />
    {result.status === "ready" && (items.length ? <div className="table-wrap exercise-results"
      data-details={import.meta.env.GYMTRACKER_EXERCISE_DETAILS}>
      <table className="catalogue-table" aria-label="Справочник упражнений">
        <thead><tr><th>Упражнение</th><th>Описание</th><th>Тип нагрузки</th></tr></thead>
        <tbody>{items.map(item => <tr key={item.id} data-selected={item.id === selectedId}
          onClick={() => setSelectedId(item.id)}>
          <td><label className="radio-name"><input type="radio" name={group} checked={selectedId === item.id}
            onChange={() => setSelectedId(item.id)} />{item.name}</label></td>
          <td className="exercise-description"><span>{item.description || "—"}</span></td>
          <td className="load-type">{loadLabel(item)}</td>
        </tr>)}</tbody>
      </table></div> : <p className="empty" role="status">{query ? "Упражнения не найдены." : "Справочник пока пуст."}</p>)}
    {(onChoose || import.meta.env.GYMTRACKER_EXERCISE_DETAILS) && <div className="button-row dialog-actions exercise-actions">
      {import.meta.env.GYMTRACKER_EXERCISE_DETAILS && <button type="button" className="secondary exercise-more"
        disabled={!selected} onClick={() => setDetailsOpen(true)}>Подробнее</button>}
      {onChoose && <>
        <button type="button" className="secondary" onClick={onCancel}>Отмена</button>
        <button type="button" disabled={!selected} onClick={() => onChoose(selected)}>Выбрать</button>
      </>}
    </div>}
    {import.meta.env.GYMTRACKER_EXERCISE_DETAILS && detailsOpen && selected &&
      <ExerciseDetails exercise={selected} onClose={closeDetails} />}
  </>;
}
