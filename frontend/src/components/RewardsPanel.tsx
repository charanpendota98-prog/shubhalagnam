"use client";

/**
 * Rewards progress card on the referral page. Shows only when the server says
 * display is on (stage 2). Every number comes from the server; a failed read
 * shows nothing rather than a zero. Language changes only swap labels, the
 * loaded data stays.
 */
import { useEffect, useState } from "react";
import { useLang } from "@/lib/lang";
import { apiGet } from "@/lib/api";

type Level = { name: string; at: number; remaining: number } | null;
type View = {
  display: boolean;
  balances: { locked: number; pending: number; available: number; cancelled: number };
  level: string;
  qualified_referrals: number;
  next_level: Level;
  withdraw_minimum: number;
  progress_to_minimum: number;
  payouts_open: boolean;
  note_en: string;
  note_te: string;
};

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v) && v >= 0;

export function validRewards(d: unknown): d is View {
  const v = d as View | null;
  if (!v || typeof v !== "object" || typeof v.display !== "boolean") return false;
  const b = v.balances;
  if (!b || !isNum(b.locked) || !isNum(b.pending) || !isNum(b.available) || !isNum(b.cancelled)) return false;
  const n = v.next_level;
  if (n !== null && (!n || typeof n !== "object" || typeof n.name !== "string" || !isNum(n.at) || !isNum(n.remaining))) return false;
  return typeof v.level === "string" && isNum(v.qualified_referrals) && isNum(v.withdraw_minimum)
    && v.withdraw_minimum > 0 && isNum(v.progress_to_minimum) && typeof v.note_en === "string" && typeof v.note_te === "string";
}

const LEVEL_TE: Record<string, string> = { Bronze: "బ్రాంజ్", Silver: "సిల్వర్", Gold: "గోల్డ్", Platinum: "ప్లాటినం", Elite: "ఎలైట్" };
const inr = (n: number) => `₹${Math.round(n)}`;

// Last good read per member. A language change remounts the page content; keeping
// this stops the card blanking while it reloads. Cleared on any failed read.
const lastGood = new Map<string, View>();
const LAST_GOOD_MAX = 20;
function rememberGood(id: string, v: View) {
  lastGood.delete(id); // re-insert so the Map keeps recent members last
  lastGood.set(id, v);
  while (lastGood.size > LAST_GOOD_MAX) lastGood.delete(lastGood.keys().next().value as string);
}

export default function RewardsPanel({ tsapId }: { tsapId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [view, setView] = useState<View | null>(() => lastGood.get(tsapId) ?? null);

  useEffect(() => {
    let live = true;
    // A new member id without a remount must not keep the previous member's card.
    setView(lastGood.get(tsapId) ?? null);
    if (!tsapId) return;
    void apiGet<View>(`/api/rewards/${encodeURIComponent(tsapId)}`).then((res) => {
      if (!live) return;
      // Anything unexpected hides the card: never draw a guess as money.
      const good = res.ok && validRewards(res.data) && res.data.display ? res.data : null;
      if (good) rememberGood(tsapId, good); else lastGood.delete(tsapId);
      setView(good);
    });
    return () => { live = false; };
  }, [tsapId]);

  if (!view) return null;
  const pct = Math.min(100, Math.round((view.progress_to_minimum / view.withdraw_minimum) * 100));
  const levelName = te ? (LEVEL_TE[view.level] || view.level) : view.level;
  const next = view.next_level;
  return (
    <section aria-labelledby="rewards-heading" className="rounded-3xl border border-gold/30 bg-white p-4 shadow-xs sm:p-5" data-testid="rewards-panel">
      <h3 id="rewards-heading" className="text-sm font-black text-[#7A0C2E]">{te ? "🎁 మీ రివార్డ్స్" : "🎁 Your rewards"}</h3>
      <p className="mt-1 text-xs font-semibold text-gray-700">{te ? `స్థాయి: ${levelName} · అర్హత పొందిన రిఫరల్స్: ${view.qualified_referrals}` : `Level: ${levelName} · Qualified referrals: ${view.qualified_referrals}`}</p>
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
        <div className="rounded-2xl border border-gold/25 bg-[#FFF7EC] px-3 py-2"><p className="text-[10px] font-black uppercase tracking-wide text-[#8A6A1F]">{te ? "అందుబాటులో" : "Available"}</p><p className="text-xl font-black text-[#7A0C2E]">{inr(view.balances.available)}</p></div>
        <div className="rounded-2xl border border-gold/25 bg-[#FFF7EC] px-3 py-2"><p className="text-[10px] font-black uppercase tracking-wide text-[#8A6A1F]">{te ? "హోల్డ్‌లో (7 రోజులు)" : "On hold (7 days)"}</p><p className="text-xl font-black text-[#8A6A1F]">{inr(view.balances.pending)}</p></div>
        <div className="rounded-2xl border border-gold/25 bg-[#FFF7EC] px-3 py-2"><p className="text-[10px] font-black uppercase tracking-wide text-[#8A6A1F]">{te ? "వెరిఫై అయ్యాక అన్‌లాక్" : "Locked until verified"}</p><p className="text-xl font-black text-gray-700">{inr(view.balances.locked)}</p></div>
      </div>
      <div className="mt-3">
        <p className="text-xs font-bold text-gray-800">{te ? `${inr(view.withdraw_minimum)} వరకు పురోగతి: ${inr(view.progress_to_minimum)}` : `Progress to ${inr(view.withdraw_minimum)}: ${inr(view.progress_to_minimum)}`}</p>
        <div className="mt-1 h-2.5 w-full overflow-hidden rounded-full bg-amber-100" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} aria-label={te ? "కనీస మొత్తానికి పురోగతి" : "Progress to the minimum"}>
          <div className="h-full rounded-full bg-[#7A0C2E]" style={{ width: `${pct}%` }} />
        </div>
        {next && <p className="mt-1 text-[11px] text-gray-600">{te ? `${LEVEL_TE[next.name] || next.name} స్థాయికి ఇంకా ${next.remaining} రిఫరల్స్` : `${next.remaining} more qualified referrals to reach ${next.name}`}</p>}
      </div>
      <p className="mt-3 rounded-2xl bg-amber-50 px-3 py-2 text-xs font-semibold text-[#7A0C2E]" role="note">{view.payouts_open ? "" : (te ? view.note_te : view.note_en)}</p>
    </section>
  );
}
