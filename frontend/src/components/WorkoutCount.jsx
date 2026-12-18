import { getSummary } from "../api/statisticsApi.js";
import useApiRead from "../api/useApiRead.js";
import ReadStatus from "./ReadStatus.jsx";

export default function WorkoutCount({ headingId, heading: Heading = "h2" }) {
  const summary = useApiRead(getSummary);
  return <section className="metric stats-summary" aria-labelledby={headingId}>
    <Heading id={headingId}>Всего тренировок</Heading>
    <ReadStatus result={summary} />
    {summary.status === "ready" && <>
      <strong>{summary.data.workout_count}</strong><small>За всё время</small>
    </>}
  </section>;
}
