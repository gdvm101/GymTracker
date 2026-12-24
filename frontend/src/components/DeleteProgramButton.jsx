import { deleteProgram } from "../api/programsApi.js";
import DeleteButton from "./DeleteButton.jsx";

export default function DeleteProgramButton({ item, onRefresh }) {
  return <DeleteButton item={item}
    title="Удалить программу?"
    describe={program => <>Программа «<strong>{program.name}</strong>» и её план упражнений будут удалены.
      Выполненные тренировки и подходы сохранятся.</>}
    remove={deleteProgram}
    onRefresh={onRefresh}
  />;
}
