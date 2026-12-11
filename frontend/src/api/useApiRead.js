import { useEffect, useMemo, useState } from "react";
import { useSession } from "../app/SessionProvider.jsx";

export function acceptReadResponse(currentRequest, responseRequest) {
  return currentRequest === responseRequest;
}

export default function useApiRead(load) {
  const { withSession } = useSession();
  const [attempt, setAttempt] = useState(0);
  const current = useMemo(() => ({ load, withSession, attempt }), [load, withSession, attempt]);
  const [result, setResult] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    current.withSession(() => current.load(signal)).then(
      data => { if (!signal.aborted) setResult({ request: current, status: "ready", data }); },
      error => { if (!signal.aborted) setResult({ request: current, status: "error", error }); },
    );
    return () => controller.abort();
  }, [current]);
  const state = acceptReadResponse(current, result?.request) ? result : { status: "loading" };
  return { ...state, retry: () => setAttempt(value => value + 1) };
}
