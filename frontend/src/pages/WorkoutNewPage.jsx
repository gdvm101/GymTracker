import WorkoutForm from "../components/WorkoutForm.jsx";

export default function WorkoutNewPage() {
  return <>
    <div className="section-title"><h1>Новая тренировка</h1><p>Запишите, сколько повторений и с каким весом вы выполнили в каждом подходе.</p></div>
    <WorkoutForm />
  </>;
}
