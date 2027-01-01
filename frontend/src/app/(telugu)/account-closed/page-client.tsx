"use client";

// The closed screen: the only thing a closed account can reach.
//
// A member who deletes the account is told an exact date and told that until then
// the account can be taken back. This screen is that promise, and it is the whole
// of it: the date, what happens on it, the phone rule, and one button. No profile,
// no search, no contacts - the server refuses the session that would show them.

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "@/components/LocaleLink";
import { erasureDeadlineDate, memberTimeZone } from "@/lib/erasure-deadline";
import { rememberSession } from "@/lib/auth";

const CLOSED_TOKEN_KEY = "tsap_closed_token";
const CLOSED_ID_KEY = "tsap_closed_id";

type ClosedState = {
  closed?: boolean;
  due_at?: string;
  phone_held?: boolean;
  message_en?: string;
  message_te?: string;
};

function closedHeaders(json = false): Record<string, string> {
  const headers: Record<string, string> = json ? { "Content-Type": "application/json" } : {};
  try {
    const token = localStorage.getItem(CLOSED_TOKEN_KEY);
    if (token) headers["X-Tsap-Token"] = token;
  } catch {
    /* storage unavailable: the cookie session still carries the credential */
  }
  return headers;
}

function closedId(): string {
  try {
    return String(localStorage.getItem(CLOSED_ID_KEY) || "");
  } catch {
    return "";
  }
}

export default function AccountClosedPage({ lang = "te" }: { lang?: "te" | "en" } = {}) {
  const te = lang !== "en";
  const router = useRouter();
  const [state, setState] = useState<ClosedState | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [restored, setRestored] = useState(false);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const res = await fetch("/api/user/closed-state", {
          headers: closedHeaders(),
          credentials: "include",
        });
        const data = (await res.json().catch(() => ({}))) as ClosedState & { detail?: unknown };
        if (!alive) return;
        if (res.ok && data?.closed) {
          setState(data);
        } else {
          setError(
            te
              ? "ఈ ఖాతా మూసిన స్థితిలో లేదు. కొనసాగడానికి మళ్లీ sign in అవ్వండి."
              : "This account is not closed. Sign in again to continue."
          );
        }
      } catch {
        if (alive) setError(te ? "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి." : "Network problem. Please try again.");
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const restore = async () => {
    const id = closedId();
    if (!id || busy) return;
    setBusy(true);
    setError(null);
    try {
      const res = await fetch("/api/user/restore-visibility", {
        method: "POST",
        headers: closedHeaders(true),
        credentials: "include",
        body: JSON.stringify({ tsap_id: id }),
      });
      const data = (await res.json().catch(() => ({}))) as { auth_token?: string; session_restored?: boolean };
      if (!res.ok) {
        setError(te ? "ఖాతాను తిరిగి పొందలేకపోయాం. ఏమీ మార్చలేదు." : "The account could not be restored. Nothing was changed.");
        return;
      }
      if (data?.auth_token) rememberSession(id, String(data.auth_token), true);
      try {
        localStorage.removeItem(CLOSED_TOKEN_KEY);
        localStorage.removeItem(CLOSED_ID_KEY);
      } catch {
        /* ignore */
      }
      setRestored(true);
      router.push("/me");
    } catch {
      setError(te ? "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి." : "Network problem. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const dueLabel = state?.due_at
    ? erasureDeadlineDate(String(state.due_at), te ? "te-IN" : "en-IN", memberTimeZone())
    : "";

  return (
    <div className="min-h-dvh bg-slate-50 px-4 py-10">
      <div className="mx-auto w-full max-w-lg rounded-3xl border-2 border-rose-200 bg-white p-6 shadow-sm space-y-4">
        <h1 className="text-lg font-black text-rose-900">
          {te ? "మీ ఖాతా మూసివేయబడింది" : "Your account is closed"}
        </h1>

        {loading ? (
          <p className="text-sm text-slate-600">{te ? "చూస్తున్నాం…" : "Checking…"}</p>
        ) : restored ? (
          <p className="text-sm text-emerald-800">
            {te ? "మీ ఖాతా తిరిగి వచ్చింది. మీ ప్రొఫైల్‌కి వెళ్తున్నాం…" : "Your account is back. Taking you to your profile…"}
          </p>
        ) : (
          <>
            {dueLabel ? (
              <div className="rounded-2xl border border-rose-200 bg-rose-50/60 p-4">
                <p className="text-[11px] font-bold text-rose-900">
                  {te ? "మీ డేటా తొలగింపు తేది" : "Your data is erased on"}
                </p>
                <p className="text-base font-black text-rose-900">{dueLabel}</p>
                <p className="text-[11px] text-slate-600">{te ? "(మీ సమయం ప్రకారం)" : "(your local time)"}</p>
              </div>
            ) : null}

            <p className="text-sm leading-relaxed text-slate-700">
              {te ? state?.message_te : state?.message_en}
            </p>

            {error ? <p className="text-sm font-bold text-rose-700">{error}</p> : null}

            <button
              type="button"
              onClick={() => void restore()}
              disabled={busy || !closedId()}
              className="w-full rounded-2xl bg-emerald-600 px-4 py-3 text-sm font-black text-white disabled:opacity-50"
            >
              {busy
                ? te ? "తిరిగి తెస్తున్నాం…" : "Restoring…"
                : te ? "నా ఖాతాను తిరిగి పొందండి" : "Restore my account"}
            </button>
            <p className="text-[11px] leading-relaxed text-slate-500">
              {te
                ? "తిరిగి పొందితే తొలగింపు రద్దు అవుతుంది, మీ ప్రొఫైల్ మళ్లీ కనిపిస్తుంది."
                : "Restoring cancels the erasure and your profile becomes visible again."}
            </p>
          </>
        )}

        <p className="text-[11px] text-slate-500">
          <Link href="/login" className="underline">
            {te ? "వేరే ఖాతాతో sign in అవ్వండి" : "Sign in with another account"}
          </Link>
        </p>
      </div>
    </div>
  );
}
