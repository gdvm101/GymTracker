import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { authApi } from "../api/authApi.js";

const Session = createContext(null);

export function useSession() {
  return useContext(Session);
}

export function SessionProvider({ children }) {
  const [session, setSession] = useState({ status: "loading", user: null });
  const csrf = useRef(null);
  const generation = useRef(0);
  const initialized = useRef(false);
  const channel = useRef(null);
  const { pathname, key: locationKey } = useLocation();
  const previousPath = useRef(pathname);

  const clear = useCallback((message = "", logoutLocationKey = null) => {
    generation.current++;
    csrf.current = null;
    setSession({ status: "guest", user: null, message, logoutLocationKey });
  }, []);

  const refresh = useCallback(async () => {
    const current = ++generation.current;
    let token = null;
    setSession({ status: "loading", user: null });
    try {
      const user = await authApi.getMe(value => { token = value; });
      if (current !== generation.current) return;
      if (!token) throw new Error("Не удалось подтвердить сеанс. Повторите проверку.");
      csrf.current = token;
      setSession({ status: "authenticated", user });
    } catch (error) {
      if (current !== generation.current) return;
      csrf.current = null;
      if (error.status === 401 || error.code === "ACCOUNT_BLOCKED") {
        clear(error.code === "UNAUTHENTICATED" ? "" : error.message);
      } else {
        setSession({ status: "error", user: null, message: error.message });
      }
    }
  }, [clear]);

  useLayoutEffect(() => {
    const changed = previousPath.current !== pathname;
    previousPath.current = pathname;
    if (changed && pathname.toLowerCase().replace(/\/+$/, "") === "/app/profile" && session.status === "authenticated") {
      refresh();
    }
  }, [pathname, session.status, refresh]);

  useEffect(() => {
    if (!initialized.current) {
      initialized.current = true;
      refresh();
    }
    // Tabs sharing the session cookie exchange only a change notification.
    const bus = typeof BroadcastChannel === "function" ? new BroadcastChannel("gymtracker-session") : null;
    channel.current = bus;
    if (bus) bus.onmessage = () => refresh();
    const onReturn = event => { if (event.persisted) refresh(); };
    window.addEventListener("pageshow", onReturn);
    return () => {
      bus?.close();
      channel.current = null;
      window.removeEventListener("pageshow", onReturn);
    };
  }, [refresh]);

  const withSession = useCallback(async operation => {
    const current = generation.current;
    try {
      return await operation(csrf.current);
    } catch (error) {
      if (current === generation.current && (error.status === 401 || error.code === "ACCOUNT_BLOCKED")) {
        clear(error.code === "UNAUTHENTICATED" ? "Войдите снова, чтобы продолжить." : error.message);
      }
      throw error;
    }
  }, [clear]);

  async function signIn(credentials) {
    await authApi.login(credentials);
    channel.current?.postMessage("changed");
    await refresh();
  }

  async function signOut() {
    try {
      await authApi.logout(csrf.current);
    } catch (error) {
      if (error.status !== 401) throw error;
    }
    clear("", locationKey);
    channel.current?.postMessage("changed");
  }

  async function updateProfile(patch) {
    const current = generation.current;
    const profile = await withSession(token => authApi.updateProfile(patch, token));
    if (current === generation.current) {
      setSession(previous => ({ ...previous, user: { ...previous.user, ...profile } }));
    }
    return profile;
  }

  return <Session.Provider value={{ ...session, refresh, signIn, signOut, updateProfile, withSession }}>
    {children}
  </Session.Provider>;
}
