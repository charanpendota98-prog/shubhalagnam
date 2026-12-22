"use client";

/**
 * 🔒 Contact resolve landing — the only URL a contact QR encodes.
 * Opened in a browser where the viewing member is logged in, it redeems the
 * single-use token through the API (owner session required) and offers the
 * WhatsApp hand-off. The phone number is never rendered here: only a masked
 * form and a wa.me link leave this page.
 */
import { Suspense, useEffect, useRef, useState } from "react";
import Link from "@/components/LocaleLink";
import {useLang} from "@/lib/lang";
import { apiPost } from "@/lib/api";
import { POLICY_SUPPORT_EMAIL } from "@/lib/policy-facts";
import { SITE_CONFIG } from "@/lib/site-config";

type ResolveOk = { ok: true; wa_link: string; phone_masked: string };
type State =
  | { phase: "working" }
  | { phase: "ready"; waLink: string; masked: string }
  | { phase: "error"; message: string }
  | { phase: "login" };

function ResolveInner() {
  // The token rides in the URL fragment: browsers never send it to the server,
  // proxies or Referer headers, so it stays out of access logs. It is read once
  // and removed from the address bar.
  const [token, setToken] = useState<string | null>(null);
  const [state, setState] = useState<State>({ phase: "working" });
  // One redeem per attempt: the token is single-use, so a retry must re-issue
  // the same request rather than being blocked by the first attempt.
  const redeemed = useRef(-1);
  const [attempt, setAttempt] = useState(0);
  const {lang}=useLang();
  const te = lang === "te";

  const fragmentToken = useRef<string | null>(null);

  useEffect(() => {
    // Read the fragment once and keep it in a ref. React Strict Mode (dev) runs
    // effects twice; the second run would see the already-cleared address bar
    // and overwrite the token with an empty one.
    if (fragmentToken.current === null) {
      const m = /(?:^#|&)t=([^&]+)/.exec(window.location.hash || "");
      let t = "";
      try { t = m ? decodeURIComponent(m[1]).slice(0, 256) : ""; } catch { t = ""; }
      if (window.location.hash) window.history.replaceState(null, "", window.location.pathname);
      fragmentToken.current = t;
    }
    setToken(fragmentToken.current);
  }, []);

  useEffect(() => {
    if (token === null) return;    // fragment not read yet
    if (redeemed.current === attempt) return;   // redeem once per attempt: the token is single-use
    redeemed.current = attempt;
    if (!token) {
      setState({ phase: "error", message: te ? "QR లింక్ పూర్తిగా లేదు — మళ్లీ QR క్రియేట్ చేయండి." : "The QR link is incomplete — please create a fresh QR." });
      return;
    }
    void apiPost<ResolveOk>("/api/contact/resolve", { token }).then(({ ok, data, needsLogin, errorTelugu }) => {
      if (ok && data?.ok && data.wa_link) {
        /* The token is single-use and the fragment was stripped on mount, so a navigation
           from here would leave the member on a page saying their link is invalid. Tell
           the language switch to repaint in place rather than navigate. */
        try { document.documentElement.dataset.langKeep = "1"; } catch { /* ignore */ }
        setState({ phase: "ready", waLink: String(data.wa_link), masked: String(data.phone_masked || "") });
      } else if (needsLogin) {
        setState({ phase: "login" });
      } else {
        setState({ phase: "error", message: errorTelugu || (te ? "ఈ QR ఇక చెల్లదు (ఎక్స్‌పైరీ అయింది లేదా ఇప్పటికే వాడారు)." : "This QR is no longer valid (expired or already used).") });
      }
    });
  }, [token, te, attempt]);

  return (
    <div className="mx-auto flex min-h-[60vh] max-w-md flex-col items-center justify-center px-6 py-16 text-center">
      {/* Every phase below named itself with a paragraph, so the page served no
          heading at all while its document title named it. */}
      <h1 className="mb-3 text-lg font-black text-[#7A0C2E]">{te ? "సంప్రదింపు లింక్" : "Contact link"}</h1>
      {state.phase === "working" ? (
        <p className="text-sm text-slate-600">{te ? "⏳ QR నిర్ధారిస్తున్నాం…" : "⏳ Verifying the QR…"}</p>
      ) : null}
      {state.phase === "login" ? (
        <div>
          <p className="text-base font-bold text-slate-800">{te ? "🔒 ఈ పరికరంలో మీ account కి లాగిన్ చేయండి" : "🔒 Log in to your account on this device"}</p>
          <p className="mt-2 text-sm text-slate-600">{te ? "QR యజమాని session లోనే ఇది ఓపెన్ అవుతుంది. లాగిన్ తర్వాత profile page నుండి కొత్త QR తీయండి." : "The QR opens only in its owner's session. After logging in, create a fresh QR from the profile page."}</p>
          <Link href="/login" className="mt-4 inline-block rounded-xl bg-[#7A0C2E] px-5 py-2.5 text-sm font-bold text-white">{te ? "లాగిన్" : "Log in"}</Link>
        </div>
      ) : null}
      {state.phase === "error" ? (
        <div>
          <p className="text-base font-bold text-slate-800">{state.message}</p>
          <p className="mt-2 text-sm text-slate-600">{te ? "QR 5 నిమిషాలు మాత్రమే చెల్లుంది, ఒక్కసారే పని చేస్తుంది." : "A QR stays valid for 5 minutes and works only once."}</p>
        </div>
      ) : null}
      {state.phase === "error" || state.phase === "login" ? (
        <div className="mt-6 w-full rounded-2xl border border-slate-200 bg-white p-4 text-left">
          <p className="text-sm font-bold text-slate-800">{te ? "మీకు సహాయం కావాలా?" : "Need help?"}</p>
          <p className="mt-1 text-[13px] text-slate-600 telugu">
            {te
              ? "మళ్లీ ప్రయత్నించవచ్చు, లేదా మా సహాయ బృందానికి చెప్పండి. కొత్త QR కావాలంటే, మీకు పంపిన వ్యక్తిని వాళ్ల ప్రొఫైల్ నుంచి కొత్త QR తీయమని అడగండి."
              : "Try again, or tell our support team. If you need a new QR, ask the member to create a fresh one from their profile."}
          </p>
          <div className="mt-3 flex flex-wrap gap-2 text-[13px] font-bold">
            <button
              type="button"
              onClick={() => { setState({ phase: "working" }); setAttempt((n) => n + 1); }}
              className="rounded-xl bg-[#7A0C2E] px-4 py-2 text-white"
            >
              {te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}
            </button>
            <LocaleAnchor
              href={`mailto:${POLICY_SUPPORT_EMAIL}?subject=${encodeURIComponent("Contact QR problem")}`}
              className="rounded-xl border border-[#7A0C2E]/30 px-4 py-2 text-[#7A0C2E]"
            >
              {te ? "ఇమెయిల్ చేయండి" : "Email support"}
            </LocaleAnchor>
            {SITE_CONFIG.supportLink ? (
              <LocaleAnchor
                href={SITE_CONFIG.supportLink}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-xl border border-emerald-700/40 px-4 py-2 text-emerald-800"
              >
                {te ? "వాట్సాప్ సహాయం" : "WhatsApp support"}
              </LocaleAnchor>
            ) : null}
            <Link href="/" className="rounded-xl border border-slate-300 px-4 py-2 text-slate-700">
              {te ? "హోమ్‌కు" : "Go home"}
            </Link>
          </div>
          <p className="mt-3 text-[12px] text-slate-500 break-all">
            {te ? "సహాయ ఇమెయిల్" : "Support email"}: {POLICY_SUPPORT_EMAIL}
          </p>
        </div>
      ) : null}
      {state.phase === "ready" ? (
        <div>
          <p className="text-base font-bold text-emerald-700">{te ? "✅ Contact అందుబాటులో ఉంది" : "✅ Contact is available"}</p>
          {state.masked ? <p className="mt-1 text-sm text-slate-600">{state.masked}</p> : null}
          <LocaleAnchor href={state.waLink} target="_blank" rel="noopener noreferrer"
            className="mt-4 inline-block rounded-xl bg-emerald-600 px-6 py-3 text-sm font-bold text-white">
            💬 {te ? "WhatsApp ఓపెన్ చేయండి" : "Open WhatsApp"}
          </LocaleAnchor>
          <p className="mt-3 text-[12px] text-slate-500">{te ? "నంబర్ ఈ పేజీలో చూపించం — WhatsApp లోనే కన్వర్సేషన్ కొనసాగుతుంది." : "The number is not shown on this page — the conversation continues in WhatsApp."}</p>
        </div>
      ) : null}
    </div>
  );
}

export default function ContactResolveClient() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-md px-6 py-16 text-center text-sm text-slate-600">⏳</div>}>
      <ResolveInner />
    </Suspense>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
