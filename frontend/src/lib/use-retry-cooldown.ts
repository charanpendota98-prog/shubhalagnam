"use client";

import { useCallback, useEffect, useRef, useState } from "react";

/**
 * A retry that cannot succeed is worse than no retry: the member clicks, nothing happens, and
 * nothing tells them why. When the server throttles it already sends Retry-After, so hold the
 * button shut for exactly that long and say how long it is.
 *
 * The ref is the guard and the state is the label, and both are needed: two clicks in the same
 * tick both read left === 0 before React re-renders, so the handler also asks blocked().
 */
export function useRetryCooldown() {
  const [left, setLeft] = useState(0);
  const until = useRef(0);
  useEffect(() => {
    if (left <= 0) return;
    const t = setTimeout(() => setLeft((n) => (n <= 1 ? 0 : n - 1)), 1000);
    return () => clearTimeout(t);
  }, [left]);
  const start = useCallback((seconds: number) => {
    const s = Math.max(1, Math.min(300, Math.round(Number(seconds) || 60)));
    until.current = Date.now() + s * 1000;
    setLeft(s);
  }, []);
  const blocked = useCallback(() => Date.now() < until.current, []);
  return { left, start, blocked };
}

/** Seconds to wait after a 429, from Retry-After when the response carries one. */
export function retryAfterSeconds(res: Response | null | undefined, fallback = 60): number {
  try {
    const raw = res?.headers?.get("retry-after");
    const n = Number.parseInt(String(raw ?? ""), 10);
    if (Number.isFinite(n) && n > 0) return Math.min(n, 300);
  } catch {
    /* no readable header: the fallback is the server's own default window */
  }
  return fallback;
}
