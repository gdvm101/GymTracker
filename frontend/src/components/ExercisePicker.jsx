import useModalDialog from "./useModalDialog.js";
import ExerciseCatalogue from "./ExerciseCatalogue.jsx";

export default function ExercisePicker({ onChoose, onCancel }) {
  const ref = useModalDialog();
  return <dialog className="exercise-picker" ref={ref} aria-labelledby="picker-heading"
    onCancel={event => { event.preventDefault(); onCancel(); }}>
    <h2 id="picker-heading" tabIndex={-1} autoFocus>Выберите упражнение</h2>
    <ExerciseCatalogue onChoose={onChoose} onCancel={onCancel} />
  </dialog>;
}
