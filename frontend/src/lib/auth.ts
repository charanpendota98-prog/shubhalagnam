/**
 * 🔐 Auth helpers (OTP/password login + token state); demo sign-in is retired.
 * Private API (inbox/credits/views/saved/blocks/referral) ki token kavali — IDOR fix.
 */
"use client";

import { useCallback, useEffect, useState } from "react";
import { apiGet, apiPost, clearAuth, getToken, getTsapId, setToken } from "./api";

export type Session = { tsapId: string; token: string; authenticated: boolean; ready: boolean; probeFailed: boolean };

/*
 * Names from the API, and the trap in the fallback.
 *
 * /api/auth/verify returns `user` built by safe_user, and safe_user writes the name as
 * `u.get("full_name", "—")`. That default fires only when the KEY IS MISSING, not when the
 * value is empty: a record with full_name "" arrives as "" and every consumer that reads
 * `user.full_name || "—"` gets an empty string to render, not a dash. The two cases are
 * different in the data and identical-looking in the code, so check both:
 *
 *   const name = typeof user?.full_name === "string" ? user.full_name.trim() : "";
 *   const shown = name || "—";
 *
 * Do not assume the dash means "no name": it means "no key". Twenty pending members on the
 * production store carry a name today, so this is about future records and about any path
 * that writes a user without the key.
 */

type SessionProbeResult = { valid?: boolean; tsap_id?: string; failed?: boolean } | null;

// One shared in-flight probe per page. The header, the page and React's
// development double mount all ask the same question on mount, and the answer
// cannot differ between them, so they share a single request instead of one
// each. Cleared as soon as it settles: the next navigation asks the server
// again rather than trusting an answer that could be minutes old.
//
// Do not replace this with a "skip the probe when no token is stored" guard.
// A member session is an HttpOnly cookie that JavaScript cannot read, and the
// login response hands JS no token at all, so a cookie-only member has no
// local hint and would be shown as signed out.
let sessionProbe: Promise<SessionProbeResult> | null = null;

function probeSession(): Promise<SessionProbeResult> {
  if (!sessionProbe) {
    sessionProbe = apiGet<{ valid?: boolean; tsap_id?: string }>("/api/auth/verify")
      .then((result) => {
        // A 401 is the server rejecting a credential that was actually presented,
        // i.e. an expired session or a stale migration token. Drop the stale local
        // copy so the next request stops presenting it. A signed-out visitor sends
        // no credential and gets 200 valid:false, which clears nothing.
        if (result.status === 401) clearAuth();
        // Status 0 is apiFetch's own "no answer" (network error, timeout, blocked
        // path). That is not the backend saying no, and it is not a signed-out member.
        if (!result.ok && result.status === 0) return { failed: true };
        return result.ok && result.data?.valid ? result.data : null;
      })
      // A probe that never got an answer is NOT a signed-out member. It is reported as
      // such so a page that already verified the session on the server can keep what it
      // knows instead of falling back to a signed-out shell on one flaky request.
      .catch(() => ({ failed: true }))
      .finally(() => { sessionProbe = null; });
  }
  return sessionProbe;
}

export function useSession(): Session {
  const [tsapId, setTsapId] = useState("");
  const [token, setTok] = useState("");
  const [authenticated, setAuthenticated] = useState(false);
  const [probeFailed, setProbeFailed] = useState(false);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    let active = true;
    const legacyToken = getToken();
    setTok(legacyToken);
    probeSession().then((data) => {
      if (!active) return;
      if (data?.failed) { setProbeFailed(true); return; }
      const verifiedId = data?.valid ? String(data.tsap_id || "") : "";
      setTsapId(verifiedId);
      setAuthenticated(Boolean(verifiedId));
    }).finally(() => { if (active) setReady(true); });
    return () => { active = false; };
  }, []);
  return { tsapId, token, authenticated, ready, probeFailed };
}

/** Mee ID ni save cheyyi (register/login tarvata) */
export function rememberSession(tsapId: string, token: string, keep = true) {
  setToken(token, tsapId, keep);
}

export async function logout() {
  const tsapId = getTsapId();
  // Start revocation before clearing the local migration fallback. The server
  // cookie is HttpOnly and must be explicitly expired/revoked, not just hidden
  // by a client-side logout button.
  const revoke = tsapId
    ? apiPost("/api/auth/logout-everywhere", { tsap_id: tsapId })
    : Promise.resolve();
  clearAuth();
  try { await revoke; } catch { /* local logout still completes if offline */ }
}

/** OTP pampu (login) */
export function sendOtp(phone: string) {
  return apiPost<{ success: boolean; message_telugu?: string }>("/api/otp/send", { phone });
}

/** OTP verify → token + tsap_id */
export function verifyOtp(phone: string, code: string) {
  return apiPost<{ success: boolean; auth_token?: string; tsap_id?: string; has_account?: boolean; message_telugu?: string }>(
    "/api/otp/verify",
    { phone, code },
  );
}

export type AuthCapabilities = {
  password_login: boolean;
  login_identifier: "phone";
  phone_otp: boolean;
  email_recovery_configured: boolean;
  passkeys_configured: boolean;
  email_optional_at_registration: boolean;
  /** Whether a member may erase their own account. The delete route answers this. */
  erasure_self_service?: boolean;
};

export function fetchAuthCapabilities() {
  return apiGet<AuthCapabilities>("/api/auth/capabilities");
}
