"use client";

/**
 * Shared state for the help launcher and its panel.
 *
 * Two measured defects put the launcher here, both on live 7c789abd on 2026-12-24.
 *
 * 1. ITS EXISTENCE DEPENDED ON AN UNBOUNDED CALL. The launcher did not render until
 *    /api/support-bot/config answered. On the same build, same cold-cache phone profile,
 *    that call took 336 ms in one run and 12,811 ms in another, and the launcher appeared
 *    at 1,586 ms and 24,927 ms respectively: up to half a minute with no help button
 *    anywhere on the site. So `available` starts true and the button is in the first client
 *    render. Only an explicit "off" from the endpoint takes it away; no answer, a timeout or
 *    an error leaves help where the visitor can see it. The fetch is bounded at 4 s so the
 *    state always settles instead of waiting on a request that can hang.
 *
 * 2. IT SAT WHERE NO PHONE VISITOR WOULD LOOK. In the page flow at the end of the shell its
 *    box measured y = 1,373 in one run and y = 2,426 in another on an 844 px viewport, so
 *    finding support on a phone meant scrolling to the bottom of the page. It now renders in
 *    the header's control row beside the language toggle, which is the one row a thumb
 *    reaches without scrolling on every route.
 *
 * The open panel stays a fixed overlay on purpose; it covers the page only while the member
 * is using it.
 */
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

/** Long enough for a slow phone, short enough that a stuck call cannot hold the state. */
const CONFIG_TIMEOUT_MS = 4000;

export type SupportBotState = {
  /** Whether the launcher is offered. Starts true; only a definite "off" hides it. */
  available: boolean;
  open: boolean;
  setOpen: (next: boolean) => void;
  /** A 404 from the chat endpoint means the bot is off; the launcher goes with it. */
  setAvailable: (next: boolean) => void;
  /** Attach the header's button. A callback ref, because a ref object handed to a component
   *  that renders it is a ref read on a render path, which react-hooks/refs rejects - rightly:
   *  the ref is only ever written here and read inside an effect. */
  setLauncher: (element: HTMLButtonElement | null) => void;
  /** The header's launcher button, so closing the panel can return focus to it. */
  launcherRef: React.MutableRefObject<HTMLButtonElement | null>;
};

const SupportBotContext = createContext<SupportBotState | null>(null);

export function useSupportBot(): SupportBotState | null {
  return useContext(SupportBotContext);
}

export default function SupportBotProvider({ children }: { children: React.ReactNode }) {
  const [available, setAvailable] = useState(true);
  const [open, setOpen] = useState(false);
  const launcherRef = useRef<HTMLButtonElement | null>(null);
  const setLauncher = useCallback((element: HTMLButtonElement | null) => {
    launcherRef.current = element;
  }, []);

  useEffect(() => {
    let alive = true;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), CONFIG_TIMEOUT_MS);
    fetch("/api/support-bot/config", { signal: controller.signal })
      // A failing endpoint is not an answer: it must never delete the help button.
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => {
        window.clearTimeout(timer);
        if (alive && j && j.enabled !== true) setAvailable(false);
      })
      .catch(() => {
        window.clearTimeout(timer);
      });
    return () => {
      alive = false;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, []);

  return (
    <SupportBotContext.Provider value={{ available, open, setOpen, setAvailable, setLauncher, launcherRef }}>
      {children}
    </SupportBotContext.Provider>
  );
}
