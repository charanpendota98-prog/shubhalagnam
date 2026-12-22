"use client";

/**
 * Does this deployment let a member erase their own account?
 *
 * The answer comes from the same function the delete route calls, through
 * /api/auth/capabilities. The account page's control and the privacy copy both
 * read it, so neither can claim a door the route would refuse. Asking once per
 * page load is enough: the flag does not change under a live page, and a second
 * request would only be a second source of truth.
 *
 * `null` means "not answered yet". The control stays hidden until the answer is
 * yes, and the copy keeps the request route until then, because a page must never
 * promise a control it has not confirmed exists.
 */
import { useEffect, useState } from "react";
import { fetchAuthCapabilities } from "./auth";

let pending: Promise<boolean> | null = null;

export function readErasureSelfService(): Promise<boolean> {
  if (!pending) {
    pending = fetchAuthCapabilities()
      .then((result) => Boolean(result.ok && result.data?.erasure_self_service))
      .catch(() => false);
  }
  return pending;
}

export function useErasureSelfService(): boolean | null {
  const [value, setValue] = useState<boolean | null>(null);
  useEffect(() => {
    let live = true;
    readErasureSelfService().then((answer) => {
      if (live) setValue(answer);
    });
    return () => {
      live = false;
    };
  }, []);
  return value;
}
