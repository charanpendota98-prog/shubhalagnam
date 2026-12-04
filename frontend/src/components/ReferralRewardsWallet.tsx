"use client";

/**
 * Step 11b-2: member rewards wallet + bonus progress.
 *
 * Reads GET /api/referral/{id}/rewards-wallet. That route is a 404 until the
 * server flag MANA_VIVAHA_REFERRAL_WALLET_UI_ENABLED is exactly "1", so this
 * panel renders nothing while the flag is off (no placeholder, no request
 * errors shown). Integer paise only; an invalid payload also renders nothing.
 * No withdraw control lives here and no share text is produced here.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { useLang } from "@/lib/lang";
import { authHeaders } from "@/lib/api";
import {
  formatPaise, countdownLabel, progressPercent, rowLabel, stateLabel, parseRewardsWallet,
} from "@/lib/referral-wallet-view.mjs";
import ReferralSharePrompt from "@/components/ReferralSharePrompt";

const REFRESH_MS = 60_000;

export default function ReferralRewardsWallet({ tsapId, shareCode = "" }: { tsapId: string; shareCode?: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [data, setData] = useState<any>(null);
  const inflight = useRef<AbortController | null>(null);

  const load = useCallback(async () => {
    if (!tsapId) return;
    inflight.current?.abort();
    const controller = new AbortController();
    inflight.current = controller;
    try {
      const res = await fetch(`/api/referral/${encodeURIComponent(tsapId)}/rewards-wallet?limit=50`, {
        headers: authHeaders(), cache: "no-store", signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      if (!res.ok) { setData(null); return; }
      setData(parseRewardsWallet(await res.json()));
    } catch {
      if (!controller.signal.aborted) setData(null);
    }
  }, [tsapId]);

  useEffect(() => {
    setData(null);
    void load();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") void load();
    }, REFRESH_MS);
    return () => { window.clearInterval(timer); inflight.current?.abort(); };
  }, [load]);

  if (!data) return null;
  const w = data.wallet, p = data.progress, next = p.next_achievement;
  const pct = progressPercent(p.paid_referrals, next);

  return (
    <section
      data-testid="referral-rewards-wallet"
      aria-label={te ? "మీ రివార్డ్స్ వాలెట్" : "Your rewards wallet"}
      className="rounded-3xl border border-gold/30 bg-white p-4 shadow-sm"
    >
      {!data.rewards_open && (
        <p role="status" data-testid="rewards-tracking-only" className="mb-3 rounded-2xl bg-[#FFF7EC] px-3 py-2 text-sm font-semibold text-[#7A0C2E]">
          {te
            ? "రివార్డులు ఇంకా మొదలవ్వలేదు. మీ రిఫరళ్లు నమోదవుతున్నాయి."
            : "Rewards are not open yet. Your referrals are being tracked."}
        </p>
      )}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {([
          ["pending", te ? "పెండింగ్" : "Pending", w.pending_paise],
          ["available", te ? "అందుబాటులో" : "Available", w.available_paise],
          ["holdback", te ? "హోల్డ్‌బ్యాక్" : "Held back", w.holdback_paise],
          ["lifetime", te ? "మొత్తం జమ" : "Credited so far", w.lifetime_credited_paise],
        ] as [string, string, number][]).map(([key, label, paise]) => (
          <div key={key} className="rounded-2xl border border-gold/25 bg-[#FFF7EC] px-3 py-2">
            <p className="text-xs font-bold text-[#7A0C2E]">{label}</p>
            <p data-testid={`wallet-${key}`} className="text-lg font-extrabold text-[#3A0A19]">{formatPaise(paise)}</p>
          </div>
        ))}
      </div>
      {w.wallet_state === "BLOCKED_RECOVERY" && (
        <p role="status" className="mt-3 text-sm font-semibold text-[#7A0C2E]">
          {te
            ? "రీఫండ్ల వల్ల బ్యాలెన్స్ మైనస్‌లో ఉంది. కొత్త రివార్డులతో అది సరిచేయబడుతుంది."
            : "A refund left your balance below zero. New rewards will settle it first."}
        </p>
      )}
      <div className="mt-4">
        <p className="text-sm font-bold text-[#3A0A19]">
          {next
            ? (te
                ? `${p.paid_referrals} / ${next.n} — తదుపరి బోనస్‌కు ${next.remaining} మిగిలింది`
                : `${p.paid_referrals} of ${next.n} to your next bonus (${next.remaining} to go)`)
            : (te ? "అన్ని అచీవ్‌మెంట్లు పూర్తి" : "All achievements reached")}
        </p>
        <div
          role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct}
          aria-label={te ? "తదుపరి బోనస్ వైపు పురోగతి" : "Progress to your next bonus"}
          className="mt-2 h-3 w-full overflow-hidden rounded-full bg-[#F3E3D0]"
        >
          <div className="h-full rounded-full bg-[#7A0C2E]" style={{ width: `${pct}%` }} />
        </div>
        <p className="mt-1 text-xs font-semibold text-[#7A0C2E]">{te ? "బ్యాడ్జ్" : "Badge"}: {p.badge}</p>
      </div>
      {data.statement.length > 0 && (
        <ul className="mt-4 divide-y divide-gold/20" aria-label={te ? "స్టేట్‌మెంట్" : "Statement"}>
          {data.statement.map((r: any) => {
            const when = r.state === "PENDING"
              ? countdownLabel(r.available_in_seconds, te)
              : r.state === "AVAILABLE_WITH_HOLDBACK" ? countdownLabel(r.fully_released_in_seconds, te) : "";
            return (
              <li key={r.id} data-testid="wallet-row" className="flex items-start justify-between gap-3 py-2 text-sm">
                <span>
                  <span className="font-bold text-[#3A0A19]">{rowLabel(r.type, te)}</span>
                  {stateLabel(r.state, te) && <span className="ml-2 text-xs text-[#7A0C2E]">{stateLabel(r.state, te)}</span>}
                  {when && <span className="block text-xs text-[#7A0C2E]">{te ? "విడుదల" : "Unlocks"} {when}</span>}
                </span>
                <span className="font-extrabold text-[#3A0A19]">{formatPaise(r.amount_paise)}</span>
              </li>
            );
          })}
        </ul>
      )}
      <ReferralSharePrompt shareCode={shareCode} allowed={data.share_prompts_allowed === true} />
    </section>
  );
}
