import { useCallback, useEffect, useRef } from "react";
import { BarController, BarElement, CategoryScale, Chart, LinearScale, Tooltip } from "chart.js";
import { getProgress } from "../api/statisticsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatCalendarDate } from "../app/calendar.js";
import { formatWeight } from "../app/weight.js";
import ProgressTable from "./ProgressTable.jsx";
import ReadStatus from "./ReadStatus.jsx";

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip);

const valueLabels = {
  id: "workoutValues",
  afterDatasetsDraw(chart) {
    const bars = chart.getDatasetMeta(0).data;
    const values = chart.data.datasets[0].data.map(formatWeight);
    const ctx = chart.ctx;
    ctx.save();
    ctx.font = "600 13px system-ui, sans-serif";
    ctx.fillStyle = "#17332c";
    ctx.textAlign = "center";
    const slot = chart.chartArea.width / bars.length;
    if (values.every(value => ctx.measureText(value).width + 8 < slot)) {
      bars.forEach((bar, i) => ctx.fillText(values[i], bar.x, bar.y - 6));
    }
    ctx.restore();
  },
};

function WeightBars({ exerciseName, points }) {
  const canvas = useRef(null);
  useEffect(() => {
    const chart = new Chart(canvas.current, {
      type: "bar",
      data: {
        labels: points.map(point => formatCalendarDate(point.date)),
        datasets: [{
          label: "Максимальный вес, кг",
          data: points.map(point => point.value),
          backgroundColor: "#357455",
          hoverBackgroundColor: "#164d40",
          borderRadius: 4,
          maxBarThickness: 55,
        }],
      },
      options: {
        locale: "ru-RU",
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        layout: { padding: { top: 18 } },
        interaction: { mode: "index", intersect: false },
        scales: {
          x: { title: { display: true, text: "Дата" }, grid: { display: false },
            ticks: { autoSkip: true, maxRotation: 0, autoSkipPadding: 12 } },
          y: { beginAtZero: true, grace: "12%", title: { display: true, text: "Вес, кг" },
            grid: { color: "#e0e8e1" }, ticks: { maxTicksLimit: 6 } },
        },
        plugins: { tooltip: { displayColors: false, callbacks: {
          title: ([item]) => item.label + " · Тренировка № " + points[item.dataIndex].workout_id,
          label: item => formatWeight(item.parsed.y) + " кг",
        } } },
      },
      plugins: [valueLabels],
    });
    return () => chart.destroy();
  }, [points]);

  return <>
    <div className="chart-canvas"><canvas ref={canvas} role="img"
      aria-label={"График рабочего веса, " + exerciseName} aria-describedby="chart-range chart-values" /></div>
    <details className="chart-data"><summary id="chart-values">Значения графика</summary>
      <ProgressTable points={points} label="Значения графика по тренировкам" showWorkout />
    </details>
  </>;
}

export default function ProgressChart({ exerciseId, exerciseName, period }) {
  const { date_from, date_to } = period;
  const load = useCallback(signal => getProgress(exerciseId, signal, { date_from, date_to }), [exerciseId, date_from, date_to]);
  const result = useApiRead(load);

  return <section className="weight-chart" aria-labelledby="chart-title">
    <h3 id="chart-title">График рабочего веса</h3>
    <ReadStatus result={result} />
    {result.status === "ready" && (result.data.points.length
      ? <WeightBars points={result.data.points} exerciseName={exerciseName} />
      : <p className="empty" role="status">Пока нет результатов по упражнению за этот период.</p>)}
  </section>;
}
