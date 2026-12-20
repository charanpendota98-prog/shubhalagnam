"use client";

/**
 * 📢 List status announcer — one live region that carries both ends of a read.
 * ---------------------------------------------------------------------------
 * A list page used to announce only that it was loading. The skeleton carried
 * the message, and the skeleton unmounts the moment the data arrives; removing
 * a live region is not a change a screen reader reports, so a screen-reader user
 * was told to wait and then heard nothing at all on a page that had loaded.
 *
 * So this region is mounted by the page itself, before the request starts, and
 * stays mounted after it finishes. The same element says "loading", then says
 * what actually arrived (or that nothing did).
 *
 * Two details decide whether it works:
 *
 * • The first message is set in an effect, not rendered inline. A live region
 *   that is born already holding text is usually not announced — the region is
 *   new, so the text is not a change to it. Starting empty and setting the
 *   message one commit later makes "loading" a real change, exactly like the
 *   "loaded" message that follows it.
 * • It is hidden with the clip-based `sr-only` utility, never `display:none` or
 *   `visibility:hidden`. Those take the region out of the accessibility tree and
 *   silence it completely, which is the common mistake this comment is here to
 *   stop someone "fixing" later.
 *
 * `data-state` carries the same state as a machine-readable fact, so a spec can
 * assert "this list is not announcing a load" without pinning either locale's
 * prose - a prose pin is what went stale when the copy moved.
 *
 * Polite, not assertive: loading is not an emergency. Error states stay silent
 * here — those surfaces already carry `role="alert"`, and repeating the same
 * failure in a second region would announce it twice.
 */

import { useEffect, useState } from "react";

export type ListReadState = "loading" | "ready" | "error" | "idle";

export default function ListStatusAnnouncer({
  state,
  loading,
  loaded,
  testId = "list-status",
}: {
  state: ListReadState;
  /** Announced when the read starts. */
  loading: string;
  /** Announced when the read finishes: say what arrived, or that nothing did. */
  loaded: string;
  testId?: string;
}) {
  const [message, setMessage] = useState("");
  useEffect(() => {
    setMessage(state === "loading" ? loading : state === "ready" ? loaded : "");
  }, [state, loading, loaded]);
  return (
    <p
      role="status"
      aria-live="polite"
      aria-atomic="true"
      data-testid={testId}
      data-state={state}
      className="sr-only"
    >
      {message}
    </p>
  );
}
