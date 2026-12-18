import { useCallback } from "react";
import { getVolume } from "../api/statisticsApi.js";
import useApiRead from "../api/useApiRead.js";
import { formatWeight } from "../app/weight.js";
import ReadStatus from "./ReadStatus.jsx";

export default function TrainingVolume({ period }) {
  const { date_from, date_to } = period;
  const load = useCallback(signal => getVolume(signal, { date_from, date_to }), [date_from, date_to]);
  const result = useApiRead(load);

  return <section className="stats-volume" aria-labelledby="volume-title">
    <h3 id="volume-title">Тренировочный объём</h3>
    <p>Сумма произведений веса на число повторений по всем упражнениям с внешним отягощением.</p>
    <ReadStatus result={result} />
    {result.status === "ready" && <output aria-label="Объём за выбранный период">
      <strong>{formatWeight(result.data.volume)}</strong> <span>кг·повт.</span>
    </output>}
  </section>;
}
