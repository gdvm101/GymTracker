import { useEffect, useState } from "react";
import { useSession } from "../app/SessionProvider.jsx";

export default function useApiRead(load) {
  const { withSession } = useSession();
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState({ status: "loading" });
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setState({ status: "loading" });
    withSession(() => load(signal)).then(
      data => { if (!signal.aborted) setState({ status: "ready", data }); },
      error => { if (!signal.aborted) setState({ status: "error", error }); },
    );
    return () => controller.abort();
  }, [load, withSession, attempt]);
  return { ...state, retry: () => setAttempt(value => value + 1) };
}
