import { lazy, Suspense, useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { listExercises } from "../api/exercisesApi.js";
import { getProgress, getSummary } from "../api/statisticsApi.js";
import useApiRead from "../api/useApiRead.js";
import ChartPeriod from "../components/ChartPeriod.jsx";
import { allTime } from "../components/chartPeriod.js";
import ProgressTable from "../components/ProgressTable.jsx";
import PersonalRecords from "../components/PersonalRecords.jsx";
import ReadStatus from "../components/ReadStatus.jsx";
import TrainingVolume from "../components/TrainingVolume.jsx";

const ProgressChart = import.meta.env.GYMTRACKER_CHARTS
  ? lazy(() => import("../components/ProgressChart.jsx"))
  : null;
const volumeEnabled = import.meta.env.GYMTRACKER_VOLUME;
const recordsEnabled = import.meta.env.GYMTRACKER_RECORDS;

export { acceptReadResponse as acceptProgressResponse } from "../api/useApiRead.js";

function ExerciseProgress({ exerciseId }) {
  const load = useCallback(signal => getProgress(exerciseId, signal), [exerciseId]);
  const result = useApiRead(load);
  if (result.status !== "ready") return <ReadStatus result={result} />;
  const { points } = result.data;
  if (!points.length) return <p className="empty" role="status">Для этого упражнения пока нет подходов с выполненными повторениями.</p>;
  return <ProgressTable points={points} label="Максимальный рабочий вес по тренировкам" />;
}

export default function StatisticsPage() {
  const summary = useApiRead(getSummary);
  const catalog = useApiRead(listExercises);
  const [exerciseId, selectExercise] = useState("");
  const [chartOpen, setChartOpen] = useState(false);
  const [volumeOpen, setVolumeOpen] = useState(false);
  const [recordsOpen, setRecordsOpen] = useState(false);
  const [period, setPeriod] = useState(allTime);
  const exercises = catalog.data?.items ?? [];
  const exercise = exercises.find(item => String(item.id) === exerciseId);
  const showChart = chartOpen && Boolean(exercise);
  const periodLabel = volumeOpen ? (showChart ? "Период графика и объёма" : "Период объёма") : "Период графика";
  return <>
    <div className="section-title"><h1>Статистика прогресса</h1></div>
    <div className="stats-layout">
      <section className="metric stats-summary" aria-labelledby="stats-count">
        <h2 id="stats-count">Всего тренировок</h2>
        <ReadStatus result={summary} />
        {summary.status === "ready" && <><strong>{summary.data.workout_count}</strong><small>За всё время</small></>}
      </section>
      <section className="panel stats-progress" aria-labelledby="stats-progress">
        <h2 id="stats-progress">{volumeEnabled || recordsEnabled ? "Показатели тренировок" : "Изменение рабочего веса"}</h2>
        <p className="muted">Для каждой тренировки показан самый большой вес, с которым выполнено хотя бы одно повторение.</p>
        <ReadStatus result={catalog} />
        {catalog.status === "ready" && !exercises.length && <p className="empty">В справочнике пока нет упражнений.</p>}
        <div className="stats-controls">
          {exercises.length > 0 && <div className="field stats-choice">
            <label htmlFor="stats-exercise">Упражнение</label>
            <select id="stats-exercise" value={exerciseId} onChange={event => {
              selectExercise(event.target.value);
              if (!event.target.value) setChartOpen(false);
            }}>
              <option value="">Выберите упражнение</option>
              {exercises.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </div>}
          {ProgressChart && exercises.length > 0 && <button type="button" className="chart-toggle secondary" disabled={!exercise}
            aria-expanded={showChart} aria-controls="exercise-chart" onClick={() => setChartOpen(open => !open)}>
            График
          </button>}
          {volumeEnabled && <button type="button" className="chart-toggle secondary"
            aria-expanded={volumeOpen} aria-controls="training-volume" onClick={() => setVolumeOpen(open => !open)}>
            Тренировочный объём
          </button>}
          {import.meta.env.GYMTRACKER_WEIGHT_HISTORY &&
            <Link className="button secondary chart-toggle" to="/app/body-weight">Масса тела</Link>}
          {recordsEnabled && <button type="button" className="chart-toggle secondary"
            aria-expanded={recordsOpen} aria-controls="personal-records" onClick={() => setRecordsOpen(open => !open)}>
            Личные рекорды
          </button>}
        </div>
        {recordsEnabled && <section id="personal-records" className="stats-records" aria-labelledby="record-heading" hidden={!recordsOpen}>
          <h3 id="record-heading">Личные рекорды</h3>
          {recordsOpen && <PersonalRecords />}
        </section>}
        {(ProgressChart || volumeEnabled) && <div className="stats-period-results" hidden={!showChart && !volumeOpen}>
          <ChartPeriod label={periodLabel} period={period} onApply={setPeriod} />
          {volumeEnabled && <div id="training-volume">
            {volumeOpen && <TrainingVolume period={period} />}
          </div>}
          {ProgressChart && <div id="exercise-chart">
            {showChart && <Suspense fallback={<p className="muted" role="status">Загружаем график…</p>}>
              <ProgressChart exerciseId={exerciseId} exerciseName={exercise.name} period={period} />
            </Suspense>}
          </div>}
        </div>}
        {(showChart || volumeOpen) && exercise && <h3 className="progress-all">Все тренировки</h3>}
        {exercise && <ExerciseProgress exerciseId={exerciseId} />}
      </section>
    </div>
  </>;
}
