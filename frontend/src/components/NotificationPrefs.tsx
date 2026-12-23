"use client";

import { useCallback, useEffect, useState } from "react";
import { apiDisplayMessage, authHeaders } from "@/lib/api";
import { useSession } from "@/lib/auth";
import { useLang } from "@/lib/lang";

/**
 * The match-message switch on the account page.
 *
 * Every match message we send ends with "to stop these messages: /me → Notifications",
 * so this control is what that line points at. It writes the flag the digest gate
 * already reads (digest_engine.is_opted_out) through /api/me/<id>/notifications and
 * shows the state that gate reports back, so the page cannot hold a second opinion.
 */
export default function NotificationPrefs() {
  const { lang } = useLang();
  const te = lang === "te";
  const { tsapId, authenticated, ready } = useSession();
  const [on, setOn] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [loadFailed, setLoadFailed] = useState(false);

  const load = useCallback(async () => {
    if (!authenticated || !tsapId) return;
    setLoadFailed(false);
    try {
      const res = await fetch(`/api/me/${encodeURIComponent(tsapId)}/notifications`, { headers: authHeaders() });
      const data = await res.json().catch(() => ({}));
      if (res.ok && typeof data.marketing_messages === "boolean") setOn(data.marketing_messages);
      else setLoadFailed(true);
    } catch {
      // Never hide the control silently: a member who cannot read their own setting
      // must see that, with a way to retry, instead of a page that looks like the
      // switch was never there.
      setLoadFailed(true);
    }
  }, [authenticated, tsapId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function toggle(next: boolean) {
    if (busy || !tsapId) return;
    setBusy(true);
    setNote("");
    try {
      const res = await fetch(`/api/me/${encodeURIComponent(tsapId)}/notifications`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ marketing_messages: next }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(apiDisplayMessage(data, te, "save failed"));
      setOn(Boolean(data.marketing_messages));
      setNote(te ? "సేవ్ అయింది." : "Saved.");
    } catch {
      setNote(te ? "సేవ్ అవ్వలేదు. మళ్లీ ప్రయత్నించండి." : "Not saved. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  if (!ready || !authenticated) return null;

  if (on === null) {
    return (
      <section
        aria-labelledby="notifications-heading"
        data-testid="notifications-opt-out"
        className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm"
      >
        <h2 id="notifications-heading" className="text-sm font-bold text-[#7A0C2E]">
          {te ? "సందేశాలు" : "Notifications"}
        </h2>
        {loadFailed ? (
          <p className="mt-2 text-sm text-amber-900">
            {te ? "మీ సెట్టింగ్ చదవలేకపోయాం." : "We could not read your setting."}{" "}
            <button type="button" onClick={() => void load()} className="font-bold underline">
              {te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}
            </button>
          </p>
        ) : (
          <p className="mt-2 text-sm text-stone-500">{te ? "చదువుతోంది…" : "Loading…"}</p>
        )}
      </section>
    );
  }

  return (
    <section
      aria-labelledby="notifications-heading"
      data-testid="notifications-opt-out"
      className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm"
    >
      <h2 id="notifications-heading" className="text-sm font-bold text-[#7A0C2E]">
        {te ? "సందేశాలు" : "Notifications"}
      </h2>
      <label className="mt-2 flex cursor-pointer items-start gap-3">
        <input
          type="checkbox"
          checked={on}
          disabled={busy}
          onChange={(event) => void toggle(event.target.checked)}
          className="mt-0.5 h-4 w-4 shrink-0 accent-[#7A0C2E]"
        />
        <span className="text-sm text-stone-700">
          {te
            ? "మ్యాచ్ సూచనలు, డైజెస్ట్ సందేశాలు పంపవచ్చు."
            : "Send me match suggestions and digest messages."}
        </span>
      </label>
      <p className="mt-1 text-[11px] text-stone-500">
        {on
          ? te
            ? "ఆన్ — ఇమెయిల్/WhatsApp సందేశాలు పంపబడతాయి."
            : "On — we may send these messages by email or WhatsApp."
          : te
            ? "ఆఫ్ — ఈ సందేశాలు పంపము."
            : "Off — we will not send these messages."}
      </p>
      {note ? <p role="status" className="mt-1 text-[11px] font-bold text-emerald-800">{note}</p> : null}
    </section>
  );
}
