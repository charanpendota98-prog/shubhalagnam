"use client";
/**
 * DELETE MY ACCOUNT — the screen for the destructive path that already exists.
 *
 * POST /api/user/delete-account with intent="delete" was built and tested and no
 * screen sent it: the account page's "Hide profile" modal omits `intent`, so the
 * endpoint defaulted to "hide" and the deletion path stayed unreachable. This
 * panel sends that existing path (it does not add a second deletion route) and
 * says, before the member commits, what the path actually does.
 *
 * The wording follows the endpoint and backend/retention.py, not the wish:
 *   immediate - profile out of search/directories, every session ends, accepted
 *               contacts and open requests close, sign-in is refused afterwards
 *   kept      - profile, payment and audit records; the retention job archives a
 *               profile once it is RETENTION_YEARS (default 3) old counted from
 *               creation, and archives have no purge deadline
 *   erasure   - a separate request through the published support address
 *
 * Nothing here promises a completion date, a grace period or a restore: deletion
 * is final for self-service, and the member is told so before confirming.
 */
import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { AlertTriangle, Trash2 } from "lucide-react";
import { apiDisplayMessage, apiGet, authHeaders, readApiJson } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { POLICY_SUPPORT_EMAIL } from "@/lib/policy-facts";

type Row = Record<string, unknown>;

/** The word the member has to type. Latin on purpose: it is the same in both locales. */
const CONFIRM_WORD = "DELETE";

function countOf(payload: Row | null): number | null {
  const value = payload?.accepted;
  const count = typeof value === "number" ? value : Number(value);
  return Number.isFinite(count) && count >= 0 ? count : null;
}

function failureFallback(status: number, te: boolean): string {
  if (status === 423) {
    return te
      ? "ఈ ప్రొఫైల్‌పై చట్టపరమైన లేదా వివాదపు hold ఉంది. విచారణ ముగిసే వరకు తొలగింపు ఆగుతుంది."
      : "This profile has an active legal or dispute hold. Deletion pauses until the investigation concludes.";
  }
  if (status === 503) {
    return te
      ? "ఏమీ మారలేదు. కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి."
      : "Nothing was changed. Please try again in a moment.";
  }
  if (status === 401 || status === 403) {
    return te
      ? "మళ్లీ లాగిన్ అయ్యాక ప్రయత్నించండి."
      : "Please sign in again and retry.";
  }
  return te
    ? "ఖాతాను తొలగించలేకపోయాం. మళ్లీ ప్రయత్నించండి."
    : "The account could not be deleted. Please try again.";
}

export function AccountDeletionPanel({ myId, onDeleted }: { myId: string; onDeleted: () => void }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [kept, setKept] = useState(false);
  // How many contacts this account actually loses. Read from the member's own
  // request lists so the sentence can be exact; null means "not known yet", and
  // the copy then stays conditional instead of guessing.
  const [acceptedCount, setAcceptedCount] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    const id = encodeURIComponent(myId);
    void Promise.all([apiGet<Row>(`/api/interest/inbox/${id}`), apiGet<Row>(`/api/interest/sent/${id}`)])
      .then(([inbox, sent]) => {
        if (!active || !inbox.ok || !sent.ok) return;
        const received = countOf(inbox.data);
        const outgoing = countOf(sent.data);
        if (received === null || outgoing === null) return;
        setAcceptedCount(received + outgoing);
      })
      .catch(() => { /* keep the conditional copy */ });
    return () => { active = false; };
  }, [myId]);

  const canDelete = typed.trim() === CONFIRM_WORD && !busy;

  const deleteAccount = async () => {
    if (!canDelete) return;
    setBusy(true);
    setError(null);
    setKept(false);
    try {
      // The existing path, sent as it already is: no second deletion route, and no
      // automatic retry (a replayed delete would arrive on a session it just killed).
      const res = await fetch("/api/user/delete-account", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ tsap_id: myId, intent: "delete", reason: "privacy_other" }),
      });
      const data = await readApiJson<Row>(res);
      if (res.ok && data?.success) {
        // The server has ended every session, so this browser must stop presenting
        // itself as signed in. Same keys the hide flow clears.
        try {
          localStorage.removeItem("tsap_id");
          localStorage.removeItem("tsap_token");
          localStorage.removeItem("tsap_last_id");
        } catch { /* storage can be disabled; the session is already dead server-side */ }
        onDeleted();
        return;
      }
      setError(apiDisplayMessage(data, te, failureFallback(res.status, te)));
    } catch {
      setError(te
        ? "నెట్‌వర్క్ సమస్య. మీ ఖాతాలో ఏమీ మారలేదు — మళ్లీ ప్రయత్నించండి."
        : "A network problem occurred. Nothing on your account changed. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section aria-labelledby="account-deletion-title" className="space-y-5">
      <header className="rounded-3xl border border-rose-200 bg-rose-50/60 p-5">
        <h2 id="account-deletion-title" className="flex items-center gap-2 text-lg font-black text-[#7A0C2E]">
          <Trash2 aria-hidden="true" className="h-5 w-5 shrink-0" />
          <span>{te ? "ఖాతా తొలగించు" : "Delete your account"}</span>
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-700">
          {te
            ? "ఇది మీ ఖాతాను శాశ్వతంగా మూసేస్తుంది. ప్రొఫైల్ దాచడం వేరు — దాచిన ప్రొఫైల్‌ను తర్వాత మళ్లీ చూపించుకోవచ్చు."
            : "This closes your account for good. Hiding your profile is different: a hidden profile can be shown again later."}
        </p>
      </header>

      <div className="rounded-2xl border border-slate-200 bg-white p-5">
        <h3 className="text-sm font-black text-slate-900">
          {te ? "నిర్ధారించిన వెంటనే జరిగేది" : "What happens the moment you confirm"}
        </h3>
        <ul className="mt-2 space-y-1.5 text-sm leading-relaxed text-slate-700">
          <li>{te
            ? "మీ ప్రొఫైల్ పబ్లిక్ వెతుకుడు మరియు డైరెక్టరీల నుంచి తొలగిపోతుంది."
            : "Your profile comes out of public search and the directories."}</li>
          <li>{te
            ? "మీ అన్ని సెషన్లు ముగుస్తాయి — ఈ ఫోన్‌తో పాటు మరే పరికరంలో లాగిన్ ఉన్నా."
            : "Every session ends, on this phone and on any other device you are signed in on."}</li>
          <li>{te
            ? "మీరు ఆమోదించిన సంప్రదింపు అనుమతులు రద్దు అవుతాయి, తెరిచి ఉన్న ఆసక్తి రిక్వెస్ట్‌లు మూసుకుపోతాయి."
            : "Contact permissions you accepted are revoked, and your open interest requests close."}</li>
          <li className="font-bold text-rose-900">
            {te ? "తర్వాత ఈ ఖాతాలోకి లాగిన్ అవ్వలేరు." : "You cannot sign in to this account again."}
          </li>
        </ul>
      </div>

      <div className="rounded-2xl border border-amber-200 bg-amber-50 p-5">
        <h3 className="text-sm font-black text-[#7A0C2E]">
          {te ? "తొలగించబడనిది — ఉండిపోయేది" : "What is not deleted (it is kept)"}
        </h3>
        <ul className="mt-2 space-y-1.5 text-sm leading-relaxed text-slate-800">
          <li>{te
            ? "మీ ప్రొఫైల్ రికార్డ్, చెల్లింపు రికార్డులు, audit రికార్డులు తొలగించబడవు."
            : "Your profile record, payment records and audit records are not erased."}</li>
          <li>{te
            ? "ప్రొఫైల్ create చేసిన తేదీ నుంచి 3 సంవత్సరాలు (default) దాటిన తర్వాత retention job దాన్ని archive చేసి active records నుంచి తొలగిస్తుంది. Archive copy కి ఇప్పుడు purge కాలం లేదు."
            : "Once the profile is 3 years old (the default) counted from when it was created, the retention job archives it and removes it from active records. The archive copy has no purge deadline yet."}</li>
          <li>{te
            ? "అన్ని రికార్డులు పూర్తిగా తొలగించాలంటే ఈమెయిల్‌తో erasure request పంపాలి — వివరాలు క్రింద ఉన్నాయి."
            : "Erasing every record needs a separate erasure request by email; the details are below."}</li>
        </ul>
      </div>

      {/* Stated BEFORE the confirmation, in plain words, and never behind a toggle. */}
      <div role="note" className="rounded-2xl border-2 border-rose-300 bg-rose-50 p-4">
        <p className="flex items-start gap-2 text-sm font-bold leading-relaxed text-rose-950">
          <AlertTriangle aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0" />
          <span>
            {acceptedCount === null
              ? (te
                ? "మీరు ఏదైనా సంప్రదింపును ఆమోదించి ఉంటే, ఆ సంబంధం ఇక శాశ్వతంగా ముగుస్తుంది. తర్వాత తిరిగి రాదు."
                : "If you have accepted a contact, that connection ends here for good. It does not come back later.")
              : acceptedCount > 0
                ? (te
                  ? `మీరు ఆమోదించిన సంప్రదింపులు (${acceptedCount}) ఇక శాశ్వతంగా ముగుస్తాయి. తర్వాత తిరిగి రావు.`
                  : `The ${acceptedCount} contact${acceptedCount === 1 ? "" : "s"} you accepted end here for good. ${acceptedCount === 1 ? "It does" : "They do"} not come back later.`)
                : (te
                  ? "మీరు ఇంకా ఏ సంప్రదింపును ఆమోదించలేదు — తొలగింపుతో పోయే ఆమోదించిన సంప్రదింపు ఏదీ లేదు."
                  : "You have not accepted a contact yet, so no accepted contact is lost with this deletion.")}
          </span>
        </p>
        <p className="mt-2 text-xs leading-relaxed text-rose-900">
          {te
            ? "బయట save చేసిన copies మేము తిరిగి తీసుకోలేము."
            : "Copies already saved outside the site cannot be recalled."}
        </p>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5">
        <label htmlFor="account-deletion-confirm" className="block text-sm font-bold text-slate-900">
          {te ? "నిర్ధారణకు కింద DELETE అని టైప్ చేయండి" : "Type DELETE below to confirm"}
        </label>
        <input
          id="account-deletion-confirm"
          type="text"
          value={typed}
          onChange={(event) => { setTyped(event.target.value); setKept(false); }}
          placeholder={CONFIRM_WORD}
          autoComplete="off"
          autoCapitalize="characters"
          spellCheck={false}
          aria-describedby="account-deletion-confirm-hint"
          className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2.5 font-mono text-base tracking-widest focus:border-rose-600 focus:outline-none"
        />
        <p id="account-deletion-confirm-hint" className="mt-1.5 text-xs text-slate-600">
          {te
            ? "ఇది ప్రమాదకర చర్య — ఒక్క ట్యాప్‌తో జరగదు."
            : "This is a destructive action, so one tap cannot do it."}
        </p>

        <div className="mt-4 flex flex-col gap-2 sm:flex-row">
          <button
            type="button"
            onClick={() => { setTyped(""); setKept(true); setError(null); }}
            disabled={busy}
            className="min-h-11 flex-1 rounded-2xl border border-slate-300 px-4 text-sm font-bold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
          >
            {te ? "వద్దు, ఖాతా ఉంచుకోండి" : "Keep my account"}
          </button>
          <button
            type="button"
            onClick={() => { void deleteAccount(); }}
            disabled={!canDelete}
            aria-busy={busy}
            className="min-h-11 flex-1 rounded-2xl bg-rose-700 px-4 text-sm font-extrabold text-white shadow-md hover:bg-rose-800 disabled:opacity-40"
          >
            {busy
              ? (te ? "తొలగిస్తోంది…" : "Deleting…")
              : (te ? "నా ఖాతా తొలగించు" : "Delete my account")}
          </button>
        </div>

        {error && (
          <p role="alert" className="mt-3 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-semibold text-amber-900">
            {error}
          </p>
        )}
        {kept && (
          <p role="status" className="mt-3 rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
            {te ? "మీ ఖాతాలో ఏమీ మారలేదు." : "Nothing on your account changed."}
          </p>
        )}
      </div>

      <p className="text-xs leading-relaxed text-slate-600">
        <Link href="/data-deletion" className="font-bold text-[#7A0C2E] underline">
          {te ? "తొలగింపు ఏమి చేస్తుంది, ఏమి చేయదు — పూర్తి వివరాలు" : "What deletion does and does not do"}
        </Link>
        {" · "}
        <a href={`mailto:${POLICY_SUPPORT_EMAIL}`} className="break-all font-bold text-[#7A0C2E] underline">
          {POLICY_SUPPORT_EMAIL}
        </a>
      </p>
    </section>
  );
}

/**
 * Shown in place of the whole account page once the deletion has completed.
 *
 * The way back does not depend on one mailbox: the site's help chat is mounted on
 * the public shell, so it still works for someone who has just been locked out and
 * cannot sign in, and an escalated chat lands in the support queue the team works.
 * The published support address stays as the second route.
 */
export function AccountDeletedNotice({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [chatEnabled, setChatEnabled] = useState(false);

  useEffect(() => {
    let alive = true;
    fetch("/api/support-bot/config")
      .then((response) => (response.ok ? response.json() : null))
      .then((payload) => { if (alive) setChatEnabled(Boolean(payload && payload.enabled)); })
      .catch(() => undefined);
    return () => { alive = false; };
  }, []);

  const openHelpChat = () => {
    try {
      window.dispatchEvent(new CustomEvent("manavivaha:support-open"));
    } catch { /* the chat stays where it is; the address below still works */ }
  };

  return (
    <section aria-labelledby="account-deleted-title" className="mx-auto max-w-2xl space-y-4 rounded-3xl border border-emerald-200 bg-white p-6 shadow-sm">
      <h2 id="account-deleted-title" className="text-xl font-black text-[#7A0C2E]">
        {te ? "మీ ఖాతా తొలగించబడింది" : "Your account is deleted"}
      </h2>
      <p className="text-sm leading-relaxed text-slate-700">
        {te
          ? "మీ ప్రొఫైల్ ఇప్పుడు వెతుకుడులో లేదు, మీ సెషన్లు ముగిశాయి. ఈ ఖాతాలో మళ్లీ లాగిన్ అవ్వలేరు."
          : "Your profile is out of search and your sessions have ended. You cannot sign in to this account again."}
      </p>

      <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
        <p className="text-sm font-bold text-slate-900">
          {te ? "ఈ ఖాతా మళ్లీ కావాలంటే ఏమి చెయ్యాలి" : "If you need this account back"}
        </p>
        <p className="mt-1 text-sm leading-relaxed text-slate-700">
          {te
            ? "లాగిన్ లేకుండా సైట్ టీమ్‌కు చేరే రెండు మార్గాలు ఇవి. మీ ప్రొఫైల్ ID ఇవ్వండి:"
            : "Two ways reach the site team without signing in. Give them your profile ID:"}
          {" "}
          <span className="font-mono font-bold text-slate-900">{myId}</span>
        </p>
        {chatEnabled && (
          <>
            <button
              type="button"
              onClick={openHelpChat}
              className="mt-3 inline-flex min-h-11 items-center rounded-2xl border border-[#7A0C2E] px-4 text-sm font-bold text-[#7A0C2E] hover:bg-white"
            >
              {te ? "ఇక్కడ సహాయం మెసేజ్ రాయండి" : "Write a help message here"}
            </button>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
              {te
                ? "ఇది ఈ పేజీలోనే సహాయం chat తెరుస్తుంది. మీ మెసేజ్ సైట్ టీమ్ సపోర్ట్ క్యూ కి వెళ్తుంది — లాగిన్ అక్కర్లేదు."
                : "This opens the help chat on this page. Your message goes to the site team's support queue, and you do not need to sign in."}
            </p>
          </>
        )}
        <p className="mt-2 text-sm leading-relaxed text-slate-700">
          {te ? "లేదా మీ నమోదిత ఈమెయిల్ నుంచి ఇక్కడ రాయండి: " : "Or write from your registered email address: "}
          <a href={`mailto:${POLICY_SUPPORT_EMAIL}`} className="break-all font-bold text-emerald-700 underline">
            {POLICY_SUPPORT_EMAIL}
          </a>
        </p>
      </div>

      <p className="text-sm leading-relaxed text-slate-700">
        {te
          ? "ప్రొఫైల్ రికార్డ్, చెల్లింపు మరియు audit రికార్డులు ఉంటాయి. అన్నీ పూర్తిగా తొలగించాలంటే (erasure) అది విడిగా అడగాలి."
          : "The profile record, payment and audit records are kept. Erasing every record is a separate request."}
      </p>
      <p className="text-xs leading-relaxed text-slate-600">
        <Link href="/data-deletion" className="font-bold text-[#7A0C2E] underline">
          {te ? "తొలగింపు ఏమి చేస్తుంది, ఏమి చేయదు" : "What deletion does and does not do"}
        </Link>
      </p>
      <Link
        href="/"
        className="inline-block min-h-11 rounded-2xl px-6 py-2.5 text-sm font-extrabold text-white shadow-md maroon-gradient hover:brightness-110"
      >
        {te ? "హోమ్‌పేజీకి వెళ్లండి" : "Go to the home page"}
      </Link>
    </section>
  );
}
