"use client";

/**
 * Step 11b-3: the member share prompt, shown inside the rewards wallet only.
 *
 * The server gates it (share_prompts_allowed: budget auto-hide + kill
 * switch); the local policy caps it (one per session, 14-day snooze on
 * dismiss or share, retired after 3 dismissals). Share text carries no
 * rupee amounts (referral-share-policy owns the copy and enforces this).
 */
import { useEffect, useState } from "react";
import { useLang } from "@/lib/lang";
import { WhatsAppIcon, TelegramIcon } from "@/components/BrandIcons";
import {
  claimSessionSlot, decideSharePrompt, dismissState, readState, sharedState, shareLinks, writeState,
} from "@/lib/referral-share-policy.mjs";

export default function ReferralSharePrompt({ shareCode, allowed }: { shareCode: string; allowed: boolean }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    // Decide first without claiming, then claim the session slot; if the
    // flag cannot be durably recorded (private mode, quota) never show.
    const decision = decideSharePrompt({
      now: Date.now(), state: readState(window.localStorage), sessionShown: false,
      serverAllowed: allowed, shareCode,
    });
    if (decision !== "show") return;
    let slot = "unavailable";
    try { slot = claimSessionSlot(window.sessionStorage); } catch { /* storage blocked */ }
    if (slot !== "claimed") return;
    setVisible(true);
  }, [allowed, shareCode]);

  if (!visible) return null;
  const links = shareLinks(te, shareCode);
  if (!links) return null;

  const settle = (next: (s: any, now: number) => any) => {
    const state = readState(window.localStorage);
    if (state) writeState(window.localStorage, next(state, Date.now()));
    setVisible(false);
  };

  return (
    <div
      data-testid="referral-share-prompt"
      className="mt-4 rounded-2xl border border-gold/30 bg-[#FFF7EC] p-3"
    >
      <p className="text-sm font-bold text-[#3A0A19]">
        {te ? "మన వివాహను స్నేహితులతో పంచుకోండి" : "Share Mana Vivaha with friends"}
      </p>
      <p className="mt-1 text-xs text-[#7A0C2E]">
        {te
          ? "మీ లింక్‌తో చేరిన ప్రతీ స్నేహితుడు మీ పురోగతిని ముందుకు తీసుకువెళ్తాడు."
          : "Every friend who joins through your link moves your progress forward."}
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <a
          data-testid="share-prompt-whatsapp"
          href={links.whatsapp}
          target="_blank"
          rel="noopener noreferrer"
          onClick={() => settle(sharedState)}
          className="inline-flex items-center gap-1.5 rounded-full bg-[#25D366] px-3 py-1.5 text-xs font-black text-white"
        >
          <WhatsAppIcon className="w-3.5 h-3.5 fill-white" />
          WhatsApp
        </a>
        <a
          data-testid="share-prompt-telegram"
          href={links.telegram}
          target="_blank"
          rel="noopener noreferrer"
          onClick={() => settle(sharedState)}
          className="inline-flex items-center gap-1.5 rounded-full bg-[#229ED9] px-3 py-1.5 text-xs font-black text-white"
        >
          <TelegramIcon className="w-3.5 h-3.5 fill-white" />
          Telegram
        </a>
        <button
          type="button"
          data-testid="share-prompt-dismiss"
          onClick={() => settle(dismissState)}
          className="text-xs font-semibold text-[#7A0C2E] underline"
        >
          {te ? "ఇప్పుడు వద్దు" : "Not now"}
        </button>
      </div>
    </div>
  );
}
