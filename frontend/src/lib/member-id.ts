"use client";

/**
 * 🔐 Which member id a page should act on.
 *
 * A member session is an HttpOnly cookie: JavaScript cannot read it, and the login
 * response hands JS no token. The stored id is a hint, never the session. Reading the
 * hint alone locked members out of their own account page whenever it was absent:
 * signing in with "keep me signed in" unchecked stores the id in sessionStorage, and
 * cleared storage leaves nothing at all, while the cookie session stays valid.
 *
 * Order: the id /api/auth/verify returns wins; the stored id is only a fallback for
 * the moment before that probe answers. When both exist and disagree the verified id
 * wins and replaces the stored copy, so a stale id from a previous member cannot win a
 * later read. The replacement only ever rewrites a value that was already there, so an
 * unchecked "keep me signed in" is never turned into a stored id behind the member's back.
 */
import { useEffect, useState } from "react";
import { useSession } from "./auth";

const KEY = "tsap_id";
const LAST_KEY = "tsap_last_id";

export function useMemberId(): { id: string; ready: boolean } {
  const { tsapId, authenticated, ready } = useSession();
  const [stored, setStored] = useState("");

  useEffect(() => {
    try {
      setStored(localStorage.getItem(KEY) || localStorage.getItem(LAST_KEY) || "");
    } catch {
      setStored("");
    }
  }, []);

  useEffect(() => {
    if (!authenticated || !tsapId) return;
    try {
      const current = localStorage.getItem(KEY) || "";
      if (current && current.toUpperCase() !== tsapId.toUpperCase()) {
        localStorage.setItem(KEY, tsapId);
        setStored(tsapId);
      }
    } catch {
      /* private mode: the verified session id still wins for this render */
    }
  }, [authenticated, tsapId]);

  return { id: authenticated && tsapId ? tsapId : stored, ready };
}
