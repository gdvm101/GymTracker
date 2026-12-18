import { useEffect, useMemo, useState } from "react";
import { useSession } from "../app/SessionProvider.jsx";

export function acceptReadResponse(currentRequest, responseRequest) {
  return currentRequest === responseRequest;
}

export default function useApiRead(load, delayMs = 0) {
  const { withSession } = useSession();
  const [attempt, setAttempt] = useState(0);
  const current = useMemo(() => ({ load, withSession, attempt, delayMs }), [load, withSession, attempt, delayMs]);
  const [result, setResult] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const read = () => current.withSession(() => current.load(signal)).then(
      data => { if (!signal.aborted) setResult({ request: current, status: "ready", data }); },
      error => { if (!signal.aborted) setResult({ request: current, status: "error", error }); },
    );
    let timer;
    if (current.delayMs) timer = setTimeout(read, current.delayMs);
    else read();
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [current]);
  const state = acceptReadResponse(current, result?.request) ? result : { status: "loading" };
  return { ...state, retry: () => setAttempt(value => value + 1) };
}
