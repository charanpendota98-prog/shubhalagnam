"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiGet, apiPost } from "@/lib/api";
import ListStatusAnnouncer from "@/components/ListStatusAnnouncer";
import { useLang } from "@/lib/lang";
import { confirmedEmailResend, confirmedEmailVerification } from "@/lib/email-verification-confirmation";

type Stage = "loading" | "error" | "none" | "unverified" | "verified";
// Own copy is stored as a te/en pair so it follows an in-place language switch; server text is raw and cleared on a switch.
type Notice = { kind: "ok" | "err"; te: string; en: string } | { kind: "err"; raw: string } | null;

/** Same pattern as backend _EMAIL_RE (fullmatch). */
const EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;
const INPUT = "min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-base text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E]";
const BTN = "min-h-11 rounded-xl bg-[#7A0C2E] px-5 py-2 text-sm font-bold text-white disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-[#7A0C2E]";

/**
 * Lets a member whose account has no email (phone-only) add one and verify it.
 * Add: POST /api/auth/add-email (password re-auth). Verify: POST /api/auth/verify-email.
 * Resend for an already-stored unverified email: POST /api/auth/send-verify-email.
 * The email is only "verified" once verify-email confirms it; nothing here claims delivery.
 */
export default function AccountEmailPanel({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const T = (telugu: string, english: string) => (te ? telugu : english);
  const [stage, setStage] = useState<Stage>("loading");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);
  const lock = useRef(false);
  const active = useRef(true);
  const readEpoch = useRef(0);

  useEffect(() => {
    active.current = true;
    return () => { active.current = false; readEpoch.current++; };
  }, []);

  const load = useCallback(async () => {
    const epoch = ++readEpoch.current;
    setStage("loading");
    const res = await apiGet<Record<string, any>>(`/api/profile/${encodeURIComponent(myId)}`);
    if (!active.current || epoch !== readEpoch.current) return;
    const d = res.data;
    const p = d && d.success === true && d.profile && typeof d.profile === "object" ? d.profile : null;
    if (!res.ok || !p || String(p.tsap_id || "").toUpperCase() !== myId.toUpperCase()) { setStage("error"); return; }
    const stored = typeof p.email === "string" ? p.email.trim() : "";
    setEmail(stored);
    setStage(!stored ? "none" : p.email_verified === true ? "verified" : "unverified");
  }, [myId]);

  useEffect(() => { if (myId) void load(); }, [myId, load]);
  // Server-provided notice text is in the language it was fetched in: drop it on an in-place language switch.
  useEffect(() => { setNotice((n) => (n && "raw" in n ? null : n)); }, [lang]);

  const run = async (work: () => Promise<void>) => {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setNotice(null);
    try { await work(); } finally {
      lock.current = false;
      if (active.current) { setBusy(false); setPassword(""); }
    }
  };

  // A lost response, timeout, 5xx or 409 can mean the server already changed the account, so re-read it
  // instead of leaving a stale form on screen.
  const fail = (res: { status: number; error: string; errorTelugu: string }, passwordCheck = false) => {
    // add-email and send-verify-email answer 401 for a wrong password, with mixed-language text the shared client
    // replaces by a generic "sign in again" message. Say what actually happened.
    if (res.status === 401 && passwordCheck) {
      setNotice({ kind: "err", te: "పాస్‌వర్డ్ సరిగా లేదు. మళ్లీ ప్రయత్నించండి.", en: "That password is incorrect. Try again." });
      return;
    }
    setNotice({ kind: "err", raw: te ? (res.errorTelugu || res.error) : res.error || "The request could not be completed. Please try again." });
    if (res.status === 0 || res.status === 409 || res.status >= 500) void load();
  };

  const addEmail = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const addr = email.trim().toLowerCase();
    if (!EMAIL_RE.test(addr) || addr.length > 254) { setNotice({ kind: "err", te: "సరైన ఈమెయిల్ చిరునామా ఇవ్వండి.", en: "Enter a valid email address." }); return; }
    if (!password) { setNotice({ kind: "err", te: "నిర్ధారణ కోసం మీ పాస్‌వర్డ్ ఇవ్వండి.", en: "Enter your password to confirm." }); return; }
    void run(async () => {
      const res = await apiPost<Record<string, any>>("/api/auth/add-email", { tsap_id: myId, password, email: addr });
      if (!active.current) return;
      if (!res.ok || res.data?.success !== true || res.data?.sent !== true) { fail(res, true); return; }
      setEmail(addr);
      setCode("");
      setStage("unverified");
      setNotice({ kind: "ok", te: "కోడ్ పంపమని అభ్యర్థించాం. మీ ఇన్‌బాక్స్ చూసి 8 అంకెల కోడ్ ఇవ్వండి.", en: "We asked for a code to be sent. Check your inbox and enter the 8-digit code." });
    });
  };

  const verify = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const c = code.trim();
    if (!/^\d{8}$/.test(c)) { setNotice({ kind: "err", te: "8 అంకెల కోడ్ ఇవ్వండి.", en: "Enter the 8-digit code." }); return; }
    void run(async () => {
      const res = await apiPost<Record<string, any>>("/api/auth/verify-email", { tsap_id: myId, code: c });
      if (!active.current) return;
      if (!res.ok) { fail(res); return; }
      if (!confirmedEmailVerification(res.status, res.data)) { void load(); setNotice({ kind: "err", te: "వెరిఫికేషన్ కన్ఫర్మ్ అవ్వలేదు. మళ్లీ ప్రయత్నించండి.", en: "Verification could not be confirmed. Please try again." }); return; }
      setCode("");
      setStage("verified");
      setNotice({ kind: "ok", te: "ఈమెయిల్ వెరిఫై అయింది.", en: "Email verified." });
    });
  };

  const resend = () => {
    if (!password) { setNotice({ kind: "err", te: "కోడ్ మళ్లీ పంపడానికి పాస్‌వర్డ్ ఇవ్వండి.", en: "Enter your password to resend the code." }); return; }
    void run(async () => {
      const res = await apiPost<Record<string, any>>("/api/auth/send-verify-email", { tsap_id: myId, password });
      if (!active.current) return;
      if (!res.ok) { fail(res, true); return; }
      const out = confirmedEmailResend(res.status, res.data);
      if (out === "verified") { setStage("verified"); setNotice({ kind: "ok", te: "ఈమెయిల్ ఇప్పటికే వెరిఫై అయింది.", en: "Email is already verified." }); return; }
      if (out !== "sent") { void load(); setNotice({ kind: "err", te: "కోడ్ పంపడం కన్ఫర్మ్ అవ్వలేదు. మళ్లీ ప్రయత్నించండి.", en: "Sending the code could not be confirmed. Please try again." }); return; }
      setNotice({ kind: "ok", te: "కొత్త కోడ్ పంపమని అభ్యర్థించాం.", en: "We asked for a new code to be sent." });
    });
  };

  return (
    <section className="mv-surface mv-surface__body mt-4 space-y-3" aria-label={T("ఈమెయిల్ & ఖాతా రికవరీ", "Email and account recovery")}>
      <h2 className="text-base font-extrabold text-[#7A0C2E]">{T("ఈమెయిల్ & ఖాతా రికవరీ", "Email and account recovery")}</h2>
      {/* One region for the whole read: the loading line used to unmount with
          the spinner, so the panel announced the start and never the end. The
          loaded message names the state, because that is what this panel is. */}
      <ListStatusAnnouncer
        testId="status-account-email"
        state={stage === "loading" ? "loading" : stage === "error" ? "error" : stage === "none" || stage === "unverified" || stage === "verified" ? "ready" : "idle"}
        loading={T("ఈమెయిల్ వివరాలు లోడ్ అవుతున్నాయి…", "Loading your email details…")}
        loaded={
          stage === "verified"
            ? T("ఈమెయిల్ వివరాలు లోడ్ అయ్యాయి: ధృవీకరించబడింది.", "Email details loaded: verified.")
            : stage === "unverified"
              ? T("ఈమెయిల్ వివరాలు లోడ్ అయ్యాయి: ఇంకా ధృవీకరించలేదు.", "Email details loaded: not verified yet.")
              : T("ఈమెయిల్ వివరాలు లోడ్ అయ్యాయి: ఈమెయిల్ ఇవ్వలేదు.", "Email details loaded: no email on the account.")
        }
      />
      {stage === "error" && (
        <div role="alert" className="space-y-2 text-sm text-rose-900">
          <p>{T("ఈమెయిల్ వివరాలు లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి.", "Your email details could not be loaded. Retry before making changes.")}</p>
          <button type="button" className={BTN} onClick={() => void load()}>{T("మళ్లీ ప్రయత్నించండి", "Retry email details")}</button>
        </div>
      )}
      {stage === "none" && (
        <form onSubmit={addEmail} className="space-y-3" noValidate>
          <p className="text-sm leading-relaxed text-slate-700">{T("ఈ ఖాతాకు ఈమెయిల్ లేదు. ఈమెయిల్ జోడించి వెరిఫై చేస్తే, పాస్‌వర్డ్ మర్చిపోయినప్పుడు తిరిగి పొందవచ్చు.", "This account has no email. Add and verify one so you can recover your password if you forget it.")}</p>
          <label className="block text-sm font-bold text-slate-800">{T("ఈమెయిల్", "Email address")}
            <input type="email" inputMode="email" autoComplete="email" maxLength={254} value={email} onChange={(e) => setEmail(e.target.value)} className={`${INPUT} mt-1`} />
          </label>
          <label className="block text-sm font-bold text-slate-800">{T("పాస్‌వర్డ్ (నిర్ధారణ కోసం)", "Password (to confirm)")}
            <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className={`${INPUT} mt-1`} />
          </label>
          <button type="submit" disabled={busy} className={BTN}>{busy ? T("పంపుతున్నాం…", "Sending…") : T("కోడ్ పంపండి", "Send code")}</button>
        </form>
      )}
      {stage === "unverified" && (
        <div className="space-y-3">
          <p className="text-sm leading-relaxed text-slate-700">{T("ఈమెయిల్ ఇంకా వెరిఫై చేయలేదు:", "Email not verified yet:")} <strong className="break-all">{email}</strong></p>
          <form onSubmit={verify} className="space-y-3" noValidate>
            <label className="block text-sm font-bold text-slate-800">{T("8 అంకెల కోడ్", "8-digit code")}
              <input inputMode="numeric" autoComplete="one-time-code" maxLength={8} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} className={`${INPUT} mt-1`} />
            </label>
            <button type="submit" disabled={busy} className={BTN}>{busy ? T("తనిఖీ చేస్తున్నాం…", "Checking…") : T("వెరిఫై చేయండి", "Verify email")}</button>
          </form>
          <div className="space-y-2 border-t border-slate-100 pt-3">
            <label className="block text-sm font-bold text-slate-800">{T("కోడ్ మళ్లీ కావాలా? పాస్‌వర్డ్", "Need a new code? Password")}
              <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className={`${INPUT} mt-1`} />
            </label>
            <button type="button" disabled={busy} onClick={resend} className="min-h-11 rounded-xl border border-[#7A0C2E] px-5 py-2 text-sm font-bold text-[#7A0C2E] disabled:opacity-60">{T("కోడ్ మళ్లీ పంపండి", "Resend code")}</button>
          </div>
        </div>
      )}
      {stage === "verified" && (
        <p className="text-sm leading-relaxed text-slate-700">{T("వెరిఫై చేసిన ఈమెయిల్:", "Verified email:")} <strong className="break-all">{email}</strong></p>
      )}
      {notice && <p role={notice.kind === "err" ? "alert" : "status"} className={`text-sm font-bold ${notice.kind === "err" ? "text-rose-800" : "text-emerald-800"}`}>{"raw" in notice ? notice.raw : te ? notice.te : notice.en}</p>}
    </section>
  );
}
