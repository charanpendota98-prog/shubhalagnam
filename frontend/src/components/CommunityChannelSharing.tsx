"use client";

import { useCallback, useEffect, useState } from "react";
import { apiDisplayMessage, authHeaders } from "@/lib/api";
import { useSession } from "@/lib/auth";
import { useLang } from "@/lib/lang";

/**
 * The community-channel switch on the account page.
 *
 * The privacy page and the data-rights page both tell a member they can stop
 * channel/WhatsApp sharing, and until this control existed nothing on the site
 * wrote the flag that decision needs: backend/channels_config.py read
 * community_channel_opt_in and refused the caste-specific community destination
 * without it, while no member endpoint ever set it. This control writes that one
 * flag through /api/me/<id>/community-channel-opt-in and shows the state the
 * router reports back, so the switch and the routing cannot disagree.
 *
 * It sits beside hide-from-search on purpose: both are the member's own answers
 * about where their profile may appear.
 */
export default function CommunityChannelSharing() {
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
      const res = await fetch(`/api/me/${encodeURIComponent(tsapId)}/community-channel-opt-in`, { headers: authHeaders() });
      const data = await res.json().catch(() => ({}));
      if (res.ok && typeof data.opt_in === "boolean") setOn(data.opt_in);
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
      const res = await fetch(`/api/me/${encodeURIComponent(tsapId)}/community-channel-opt-in`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ opt_in: next }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(apiDisplayMessage(data, te, "save failed"));
      setOn(Boolean(data.opt_in));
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
        aria-labelledby="community-channel-heading"
        data-testid="community-channel-opt-in"
        className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm"
      >
        <h2 id="community-channel-heading" className="text-sm font-bold text-[#7A0C2E]">
          {te ? "Community channel లో profile" : "Community channel sharing"}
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
      aria-labelledby="community-channel-heading"
      data-testid="community-channel-opt-in"
      className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm"
    >
      <h2 id="community-channel-heading" className="text-sm font-bold text-[#7A0C2E]">
        {te ? "Community channel లో profile" : "Community channel sharing"}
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
            ? "నా profile ను నా caste community channel లో పెట్టొచ్చు."
            : "List my profile in the community channel for my caste."}
        </span>
      </label>
      <p className="mt-1 text-[11px] text-stone-500">
        {on
          ? te
            ? "ఆన్ — approve అయ్యాక ఆ channel లో మీ profile పోస్ట్ అవుతుంది."
            : "On — once your profile is approved it may be posted in that channel."
          : te
            ? "ఆఫ్ — ఆ channel లో మీ profile పోస్ట్ అవ్వదు."
            : "Off — your profile is not posted there."}
      </p>
      {note ? <p role="status" className="mt-1 text-[11px] font-bold text-emerald-800">{note}</p> : null}
    </section>
  );
}
