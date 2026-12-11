import ExerciseCatalogue from "../components/ExerciseCatalogue.jsx";

export default function ExercisesPage() {
  return <>
    <div className="section-title"><h1>Справочник упражнений</h1></div>
    <section className="panel">
      <h2>Доступные упражнения</h2>
      <ExerciseCatalogue />
    </section>
  </>;
}
