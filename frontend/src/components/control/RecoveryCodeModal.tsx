"use client";

/**
 * Owner-issued password recovery code.
 *
 * For a member who has no verified email and has forgotten their password there
 * is no self-service route back in. This issues a one-time code that support
 * reads to the member through the conversation they are already having; the
 * member sets their own password with it and nobody here ever sees that password.
 *
 * The identity check is deliberately on this screen rather than in a runbook:
 * whoever answers "I forgot my password" is exactly who an attacker would be,
 * and one click would otherwise be enough to take an account over for 30 minutes.
 */
import { useEffect, useState } from "react";
import { useLang } from "@/lib/lang";
import { readApiJson } from "@/lib/api";

type Issued = {
  recovery_code: string;
  token_id: string;
  expires_at: string;
  expires_in_minutes: number;
  member?: { full_name?: string; phone_masked?: string; has_verified_email?: boolean };
  attribution_note?: string;
  next_issue_allowed_at?: string;
  issues_remaining_this_hour?: number;
};

/**
 * The API sends naive UTC ISO strings ("2026-12-21T07:20:27.123456", no Z).
 * `new Date()` reads those as LOCAL time, which in IST puts the deadline 5h30m
 * in the past: the countdown collapsed to zero and the screen offered a button
 * whose only outcome was the server's 60s refusal. Treat a zone-less string as
 * UTC, and leave anything that carries a zone alone.
 */
function parseServerTime(value?: string | null): number | null {
  const raw = String(value || "").trim();
  if (!raw) return null;
  const zoned = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw);
  const ms = new Date(zoned ? raw : raw + "Z").getTime();
  return Number.isFinite(ms) ? ms : null;
}

export default function RecoveryCodeModal({
  open, tsapId, memberName, memberDob, memberDistrict, photoUrl, csrf, onClose,
}: {
  open: boolean;
  tsapId: string;
  memberName: string;
  memberDob?: string;
  memberDistrict?: string;
  photoUrl?: string;
  csrf: string;
  onClose: () => void;
}) {
  const { lang } = useLang();
  const te = lang === "te";
  const tr = <T,>(telugu: T, english: T): T => (te ? telugu : english);

  const [checked, setChecked] = useState({ name: false, dob: false, district: false, photo: false });
  const [ticket, setTicket] = useState("");
  const [busy, setBusy] = useState(false);
  const [issued, setIssued] = useState<Issued | null>(null);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  // The server enforces a 60s cooldown and 3 codes per member per hour. The
  // screen must never invite an action that will 429, so it counts down to the
  // moment the server said the next issue is allowed. The deadline is kept per
  // member so closing and reopening the dialog cannot lose it and hand the
  // operator a button whose only outcome is the server's refusal.
  const cooldownKey = `mv_recovery_next_${tsapId}`;
  const readCooldown = (): number | null => {
    try {
      const stored = Number(localStorage.getItem(`mv_recovery_next_${tsapId}`) || 0);
      return stored > Date.now() ? stored : null;
    } catch {
      return null;
    }
  };
  const [nextAllowedAt, setNextAllowedAt] = useState<number | null>(readCooldown);
  const [nowTick, setNowTick] = useState(Date.now());

  useEffect(() => {
    if (!nextAllowedAt) return;
    const timer = setInterval(() => setNowTick(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [nextAllowedAt]);

  if (!open) return null;

  const ready = checked.name && checked.dob && checked.district && checked.photo && ticket.trim().length >= 2;

  async function issue() {
    if (!ready || busy) return;
    setBusy(true);
    setError("");
    try {
      const reason = `identity confirmed (name, DOB, district, photo); ticket ${ticket.trim()}`;
      const r = await fetch(`/api/admin/members/${encodeURIComponent(tsapId)}/recovery-code`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-Control-CSRF": csrf },
        body: JSON.stringify({ reason }),
      });
      const d = await readApiJson(r);
      if (!r.ok) throw new Error(d?.detail || "Could not issue a recovery code");
      setIssued(d as Issued);
      setCopied(false);
      const deadline = parseServerTime(d?.next_issue_allowed_at) ?? Date.now() + 60_000;
      setNextAllowedAt(deadline);
      try { localStorage.setItem(cooldownKey, String(deadline)); } catch { /* private mode */ }
      setNowTick(Date.now());
    } catch (e: any) {
      setError(String(e?.message || (te ? "కోడ్ ఇవ్వలేకపోయాం" : "Could not issue a code")));
    } finally {
      setBusy(false);
    }
  }

  async function copyCode() {
    if (!issued) return;
    try {
      await navigator.clipboard.writeText(issued.recovery_code);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  function close() {
    setChecked({ name: false, dob: false, district: false, photo: false });
    setTicket("");
    setIssued(null);
    setError("");
    setCopied(false);
    // Keep the server-derived cooldown across a close/reopen; it is the only
    // thing standing between the operator and a 429 they cannot read.
    setNextAllowedAt(readCooldown());
    onClose();
  }

  const waitMs = nextAllowedAt ? Math.max(0, nextAllowedAt - nowTick) : 0;
  const canReissue = waitMs === 0;
  const waitLabel = waitMs >= 3_600_000
    ? `${Math.ceil(waitMs / 3_600_000)} ${tr("గం", "h")}`
    : waitMs >= 60_000
    ? `${Math.ceil(waitMs / 60_000)} ${tr("నిమి", "min")}`
    : `${Math.ceil(waitMs / 1000)}${tr("సె", "s")}`;

  const expiry = issued ? new Date(parseServerTime(issued.expires_at) ?? Date.now()).toLocaleString(te ? "te-IN" : "en-IN") : "";

  return (
    <div className="fixed inset-0 z-[80] bg-black/50 backdrop-blur-sm flex items-center justify-center p-3" role="dialog" aria-modal="true" aria-label={tr("పాస్‌వర్డ్ రికవరీ కోడ్", "Password recovery code")}>
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-lg overflow-hidden">
        <div className="maroon-gradient text-white px-5 py-3 flex items-center justify-between">
          <div>
            <div className="text-sm font-black">🔑 {tr("పాస్‌వర్డ్ రికవరీ కోడ్", "Password recovery code")}</div>
            <div className="text-[11px] opacity-90 font-mono">{memberName} · {tsapId}</div>
          </div>
          <button type="button" onClick={close} className="text-white/90 hover:text-white text-lg" aria-label={tr("మూసివేయండి", "Close")}>✕</button>
        </div>

        <div className="p-5 space-y-4 max-h-[75vh] overflow-y-auto">
          {!issued && (
            <>
              <p className="text-xs leading-relaxed text-slate-700 bg-amber-50 border border-amber-200 rounded-xl p-3">
                {tr(
                  "ఈ కోడ్ ఇచ్చే ముందు సభ్యుడి గుర్తింపు నిర్ధారించండి. కోడ్ ఒకసారి మాత్రమే పనిచేస్తుంది, 30 నిమిషాల్లో ముగుస్తుంది, మరియు ఈ స్క్రీన్ నుంచి బయటకు వెళ్లాక మళ్లీ కనిపించదు.",
                  "Confirm the member's identity before issuing. The code works once, expires in 30 minutes, and is never shown again after you leave this screen."
                )}
              </p>

              <div className="rounded-xl border border-slate-200 p-3 space-y-2">
                <div className="text-[11px] font-black uppercase tracking-wide text-slate-500">{tr("గుర్తింపు నిర్ధారణ", "Identity check")}</div>
                <div className="grid grid-cols-[1fr_auto] gap-2 text-xs">
                  <span className="text-slate-600">{tr("పేరు", "Name")}</span>
                  <span className="font-bold text-navy text-right">{memberName || "—"}</span>
                  <span className="text-slate-600">{tr("పుట్టిన తేదీ", "Date of birth")}</span>
                  <span className="font-bold text-navy text-right">{memberDob || tr("సభ్యుడిని అడగండి", "ask the member")}</span>
                  <span className="text-slate-600">{tr("జిల్లా", "District")}</span>
                  <span className="font-bold text-navy text-right">{memberDistrict || "—"}</span>
                </div>
                {photoUrl ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={photoUrl} alt={tr("ప్రొఫైల్ ఫోటో", "Profile photo")} className="h-28 w-24 object-cover rounded-lg border border-slate-200" />
                ) : (
                  <div className="text-[11px] text-slate-500">{tr("ప్రొఫైల్ ఫోటో లేదు", "No profile photo on file")}</div>
                )}
                {([
                  ["name", tr("సభ్యుడి పేరు నిర్ధారించాను", "I confirmed the member's name")],
                  ["dob", tr("పుట్టిన తేదీ నిర్ధారించాను", "I confirmed the date of birth")],
                  ["district", tr("జిల్లా నిర్ధారించాను", "I confirmed the district")],
                  ["photo", tr("ప్రొఫైల్ ఫోటో సరిపోలింది", "The profile photo matches the person I spoke to")],
                ] as const).map(([key, label]) => (
                  <label key={key} className="flex items-start gap-2 text-xs text-slate-700">
                    <input
                      type="checkbox"
                      className="mt-0.5 w-4 h-4 accent-[#7A0C2E]"
                      checked={checked[key]}
                      onChange={(e) => setChecked((c) => ({ ...c, [key]: e.target.checked }))}
                    />
                    <span>{label}</span>
                  </label>
                ))}
              </div>

              <div>
                <label htmlFor="rc-ticket" className="block text-xs font-bold text-slate-700 mb-1">
                  {tr("సపోర్ట్ టికెట్ / సంభాషణ సూచన", "Support ticket or conversation reference")}
                </label>
                <input
                  id="rc-ticket"
                  value={ticket}
                  onChange={(e) => setTicket(e.target.value)}
                  maxLength={60}
                  placeholder={tr("ఉదా: ticket 1042", "e.g. ticket 1042")}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm focus:border-maroon focus:ring-1 focus:ring-maroon outline-none"
                />
              </div>

              {error && <div role="alert" className="p-3 rounded-xl text-xs font-semibold bg-red-50 text-red-700 border border-red-200">{error}</div>}

              <button
                type="button"
                onClick={issue}
                disabled={!ready || busy}
                className="w-full py-3 rounded-2xl maroon-gradient text-white font-bold text-sm shadow-md disabled:opacity-50"
              >
                {busy ? tr("కోడ్ ఇస్తున్నాం…", "Issuing…") : tr("రికవరీ కోడ్ ఇవ్వండి", "Issue recovery code")}
              </button>
              <p className="text-[11px] text-slate-500">
                {tr(
                  "కోడ్ ఇచ్చిన ప్రతి సారి ఆడిట్ లాగ్‌లో నమోదవుతుంది — నిర్వాహకుడి పేరు కాదు, షేర్డ్ అడ్మిన్ కీ మాత్రమే.",
                  "Every issue is written to the audit log. It records the shared admin key, not an individual's name."
                )}
              </p>
            </>
          )}

          {issued && (
            <>
              <div className="text-center">
                <div className="text-[11px] font-black uppercase tracking-wide text-slate-500">{tr("ఒకసారి మాత్రమే కనిపిస్తుంది", "Shown once")}</div>
                <div data-testid="recovery-code" className="mt-2 select-all font-mono text-2xl sm:text-3xl font-black tracking-[0.15em] text-maroon break-all">
                  {issued.recovery_code}
                </div>
                <button type="button" onClick={copyCode} className="mt-2 text-xs font-bold text-slate-600 hover:text-maroon underline">
                  {copied ? tr("కాపీ అయింది ✓", "Copied ✓") : tr("కాపీ చేయండి", "Copy code")}
                </button>
              </div>
              <div className="text-xs text-slate-700 bg-emerald-50 border border-emerald-200 rounded-xl p-3 space-y-1">
                <div>⏳ {tr("గడువు", "Expires")}: <b>{expiry}</b> ({issued.expires_in_minutes} {tr("నిమిషాలు", "minutes")})</div>
                <div>🆔 {tr("కోడ్ ఐడీ", "Code ID")}: <span className="font-mono">{issued.token_id}</span></div>
                <div>📞 {tr("సభ్యుడు", "Member")}: {issued.member?.phone_masked || "—"}</div>
              </div>
              <p className="text-xs leading-relaxed text-slate-700 bg-amber-50 border border-amber-200 rounded-xl p-3">
                {tr(
                  "ఈ కోడ్ ఇప్పుడే సభ్యుడికి చెప్పండి. ఈ స్క్రీన్ మూసేస్తే కోడ్ మళ్లీ కనిపించదు — అప్పుడు కొత్త కోడ్ ఇవ్వండి; కొత్త కోడ్ ఇచ్చినప్పుడు పాత కోడ్ రద్దు అవుతుంది.",
                  "Read this code to the member now. Once you close this screen it cannot be shown again — issue a new code if it is lost, and issuing a new one cancels the old one."
                )}
              </p>
              <button type="button" onClick={close} className="w-full py-3 rounded-2xl bg-slate-800 text-white font-bold text-sm">
                {tr("ముగించండి", "Done")}
              </button>
              <button
                type="button"
                disabled={!canReissue}
                onClick={() => { setIssued(null); setCopied(false); }}
                className="w-full py-2 rounded-2xl border border-slate-300 text-slate-700 font-bold text-xs disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {canReissue
                  ? tr("కొత్త కోడ్ ఇవ్వండి (పాత కోడ్ రద్దు అవుతుంది)", "Issue a new code (cancels the old one)")
                  : tr(`మరో కోడ్ ఇవ్వడానికి ${waitLabel} ఆగండి`, `You can issue another in ${waitLabel}`)}
              </button>
              {!canReissue && (
                <p className="text-[11px] text-slate-500 text-center">
                  {tr(
                    "భద్రత కోసం ఒక కోడ్ ఇచ్చిన వెంటనే మరో కోడ్ ఇవ్వలేరు; ఒక గంటలో మూడు కోడ్లు మాత్రమే.",
                    "A new code cannot be issued immediately after one is issued; three per member per hour."
                  )}
                </p>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
