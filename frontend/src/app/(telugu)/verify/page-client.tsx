"use client";
import "@/components/trust-workspace.css";

/**
 * 🤳 WAVE 17 — Verify Profile (live selfie → separately recorded review status).
 * Screenshot 6 standard: Verify Profile + Skip + "Verify with a live selfie" card.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "@/components/LocaleLink";
import { Camera, UserRound, CircleCheck, Clock3, CircleAlert, ShieldCheck, RefreshCw } from "lucide-react";
import { VerificationIcon, verificationLabel } from "@/components/VerificationIcon";
import { Duo, useDuo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import { apiDisplayMessage, authHeaders, readApiJson } from "@/lib/api";
import { useSession } from "@/lib/auth";
import VerificationProgress from "@/components/VerificationProgress";

/** One explainer row per badge type. `availEn`/`availTe` is set only on a badge a
 *  member cannot earn today, so the page never lists a check nobody can pass. */
type BadgeRow = { en: string; te: string; recordsEn: string; recordsTe: string; notEn: string; notTe: string; availEn?: string; availTe?: string };

export default function VerifyPage() {
  const { lang } = useLang();
  const te = lang === "te";
  const duo = useDuo();
  const { tsapId: verifiedId, authenticated, ready: sessionReady } = useSession();
  const tsapId = authenticated ? verifiedId : "";
  const [status, setStatus] = useState("none");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [badges, setBadges] = useState<any[]>([]);
  const [submissions, setSubmissions] = useState<any[]>([]);
  const [selfieReason, setSelfieReason] = useState("");
  const [credType, setCredType] = useState("education");
  const [docType, setDocType] = useState("");
  const [credSummary, setCredSummary] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    if (!sessionReady || !tsapId) return;
    try {
      const [r, br] = await Promise.all([
        fetch(`/api/photo/status/${encodeURIComponent(tsapId)}`, {
          headers: authHeaders(),
          credentials: "same-origin",
          cache: "no-store",
        }),
        fetch(`/api/verification/${encodeURIComponent(tsapId)}/badges`, {
          headers: authHeaders(),
          credentials: "same-origin",
          cache: "no-store",
        }),
      ]);
      if (r.ok) {
        const d = await readApiJson(r);
        setStatus(d.selfie_status || (d.selfie_verified ? "approved" : "none"));
        setSelfieReason(te ? (d.selfie_reason_te || d.selfie_reason || "") : (d.selfie_reason || ""));
      }
      if (br.ok) {
        const bd = await readApiJson(br);
        setBadges(bd.badges || []);
        setSubmissions(bd.submissions || []);
      }
    } catch { /* offline */ }
  }, [tsapId, sessionReady, te]);

  useEffect(() => { void load(); }, [load]);

  const submitCredential = async () => {
    if (!sessionReady || !tsapId) return;
    if (credSummary.trim().length < 4) {
      setMsg(te ? "వివరాలు ఎంటర్ చేయండి (ID పూర్తి నంబర్ ఇవ్వవద్దు)." : "Enter credential details (do not type full government ID numbers).");
      return;
    }
    setBusy(true); setMsg("");
    try {
      const r = await fetch(`/api/verification/${encodeURIComponent(tsapId)}/submit`, {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({ badge_type: credType, document_type: docType, summary: credSummary }),
      });
      const d = await readApiJson(r).catch(() => ({}));
      if (!r.ok) {
        setMsg(apiDisplayMessage(d, te, te ? "సబ్మిషన్ ఫెయిల్ అయింది" : "Submission failed."));
      } else {
        setDocType("");
        setCredSummary("");
        setMsg(te ? d.message_telugu : d.message_en);
        await load();
      }
    } catch {
      setMsg(te ? "అనుసంధానం కాలేదు. మళ్లీ ప్రయత్నించండి." : "Network error — please retry.");
    }
    setBusy(false);
  };

  // A link from a rejection email arrives with #verify-selfie. This card is rendered on
  // the client, so the browser looks for the fragment before the card exists, finds
  // nothing, and leaves the member at the top of the page. Land it once the card is up.
  useEffect(() => {
    if (!status) return;
    if ((window.location.hash || "").replace(/^#/, "") !== "verify-selfie") return;
    let frames = 0;
    let raf = 0;
    const land = () => {
      const target = document.getElementById("verify-selfie");
      if (target) {
        target.scrollIntoView({ block: "center", behavior: "instant" });
        target.focus?.({ preventScroll: true });
        return;
      }
      if (++frames < 40) raf = window.requestAnimationFrame(land);
    };
    raf = window.requestAnimationFrame(land);
    return () => window.cancelAnimationFrame(raf);
  }, [status]);

  const upload = async (f: File | undefined) => {
    if (!sessionReady || !f || !tsapId) return;
    setBusy(true); setMsg("");
    try {
      const fd = new FormData();
      fd.append("file", f);
      fd.append("tsap_id", tsapId);
      const r = await fetch("/api/verify/selfie", {
        method: "POST",
        headers: authHeaders(false, false),
        credentials: "same-origin",
        body: fd,
      });
      const d = await readApiJson(r).catch(() => ({}));
      if (!r.ok) {
        setMsg(apiDisplayMessage(d, te, te ? "సెల్ఫీని పంపలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "Selfie upload failed. Please try again."));
      } else {
        setMsg(apiDisplayMessage(d, te, te ? "సెల్ఫీ చెక్ కోసం పంపాం." : "Selfie submitted for review."));
        await load();
      }
    } catch {
      setMsg(te ? "అనుసంధానం కాలేదు. మళ్లీ ప్రయత్నించండి." : "No network — retry");
    }
    if (fileRef.current) fileRef.current.value = "";
    setBusy(false);
  };

  return (
    <div className="mv-trust-workspace mx-auto max-w-2xl px-4 py-8 pb-36">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl sm:text-2xl font-extrabold text-maroon min-w-0"><Camera className="mr-1 inline-block h-6 w-6 align-text-bottom" aria-hidden="true" focusable="false" /><Duo en="Verify Profile" te="ప్రొఫైల్ వెరిఫికేషన్" /></h1>
        <Link href="/matches" className="text-[13px] font-bold text-maroon shrink-0"><Duo en="Skip for now ›" te="ప్రస్తుతానికి దాటవేయండి ›" /></Link>
      </div>

      <div className="mt-4 rounded-xl border border-gold/30 bg-white p-3 text-[12px]" role="status">
        {!sessionReady ? (te ? "ఖాతా చెక్ అవుతోంది…" : "Checking your account…") : tsapId ? <>{te ? "మీ ఖాతా Profile ID:" : "Your account Profile ID:"} <span className="font-mono font-bold">{tsapId}</span></> : (te ? "మీ ప్రొఫైల్ వెరిఫై చేయడానికి login అవ్వండి." : "Sign in to verify your own profile.")}
      </div>

      {/* 👪 Most arrivals are a family checking someone else's profile, not a member
          verifying their own. That question is answered first, before any sign-in
          prompt, and every badge is described by what it records and what it does
          not — no score, no guarantee. */}
      <section aria-labelledby="verify-for-families" className="mt-4 rounded-2xl border border-gold/30 bg-white p-5">
        <h2 id="verify-for-families" className="text-[15px] font-extrabold text-maroon">
          <ShieldCheck className="mr-1 inline-block h-4 w-4 align-text-bottom" aria-hidden="true" focusable="false" />
          <Duo en="Checking someone else's profile? How to read a badge" te="వేరొకరి ప్రొఫైల్ చూస్తున్నారా? బ్యాడ్జ్ ఎలా చదవాలి" />
        </h2>
        <p className="mt-1 text-[12px] text-gray-700 telugu">
          {duo("A badge means one check was recorded for that account. It is not a score and it is not a guarantee. A profile with no badge has no recorded check at all — that is common, and it proves nothing either way.",
               "బ్యాడ్జ్ అంటే ఆ ఖాతాకు ఒక తనిఖీ నమోదు అయింది. ఇది స్కోర్ కాదు, హామీ కాదు. బ్యాడ్జ్ లేని ప్రొఫైల్‌కు ఏ తనిఖీ నమోదు కాలేదు — అది సాధారణం, దానిని ఏదో రుజువుగా తీసుకోవద్దు.")}
        </p>
        <dl className="mt-3 space-y-2 text-[12px]">
          {([
            { en: "Photo review", te: "ఫోటో రివ్యూ",
              recordsEn: "A photo was reviewed by staff and accepted for the profile.",
              recordsTe: "ఫోటోను సిబ్బంది రివ్యూ చేసి ప్రొఫైల్ కోసం అంగీకరించారు.",
              notEn: "It does not prove who is in the photo.",
              notTe: "ఫోటోలో ఎవరున్నారో నిర్ధారించదు." },
            { en: "Live selfie", te: "లైవ్ సెల్ఫీ",
              recordsEn: "A selfie was compared with the profile photo by staff.",
              recordsTe: "సెల్ఫీని ప్రొఫైల్ ఫోటోతో సిబ్బంది పోల్చారు.",
              notEn: "It is not a liveness check and not an identity check.",
              notTe: "ఇది liveness తనిఖీ కాదు, గుర్తింపు తనిఖీ కాదు." },
            { en: "Government ID review", te: "ప్రభుత్వ ID రివ్యూ",
              recordsEn: "An ID submission was reviewed by staff. Full ID numbers are not collected.",
              recordsTe: "ID సమర్పణను సిబ్బంది రివ్యూ చేశారు. పూర్తి ID నంబర్లు తీసుకోము.",
              notEn: "It does not confirm name, family, income or marital status.",
              notTe: "పేరు, కుటుంబం, ఆదాయం లేదా వైవాహిక స్థితిని నిర్ధారించదు." },
            { en: "Education / Employment", te: "విద్యార్హత / ఉద్యోగం",
              recordsEn: "A degree or employer summary was reviewed by staff.",
              recordsTe: "డిగ్రీ లేదా ఉద్యోగ వివరాల సారాంశాన్ని సిబ్బంది రివ్యూ చేశారు.",
              notEn: "It does not confirm salary or current employment.",
              notTe: "జీతం లేదా ప్రస్తుత ఉద్యోగాన్ని నిర్ధారించదు." },
          ] as BadgeRow[]).map((row) => (
            <div key={row.en} className="rounded-xl border border-gold/25 bg-cream px-3 py-2">
              <dt className="font-bold text-ink">{te ? row.te : row.en}</dt>
              <dd className="mt-0.5 text-gray-700 telugu">{te ? row.recordsTe : row.recordsEn}</dd>
              <dd className="text-[11px] text-gray-500 telugu">{te ? row.notTe : row.notEn}</dd>
              {row.availEn || row.availTe ? (
                <dd className={`mt-1 text-[11px] font-bold text-amber-900 ${te ? "telugu" : ""}`}>{te ? row.availTe : row.availEn}</dd>
              ) : null}
            </div>
          ))}
        </dl>
        <p className="mt-3 rounded-xl border border-stone-200 bg-white p-3 text-[12px] text-gray-700 telugu">
          {duo("The phone OTP badge is not offered today, so no profile carries it. It is not shown above because the service does not exist yet.",
               "ఫోన్ OTP బ్యాడ్జ్ ఇప్పుడు అందుబాటులో లేదు, కాబట్టి ఏ ప్రొఫైల్‌కూ అది ఉండదు. సేవ ఇంకా లేకపోవడంతో పైని జాబితాలో చూపించము.")}
        </p>
        <p className="mt-3 rounded-xl bg-amber-50 border border-amber-200 p-3 text-[12px] text-amber-900 telugu">
          {duo("Still unchecked on every profile: everything the member typed — name, date of birth, income, family details, marital status, horoscope — and any photo that was never sent for review. Badges show on the profile page beside those details and as a small mark on match cards.",
               "ప్రతి ప్రొఫైల్‌లో ఇంకా తనిఖీ కానివి: సభ్యుడు తానే టైప్ చేసినవి — పేరు, పుట్టిన తేదీ, ఆదాయం, కుటుంబ వివరాలు, వైవాహిక స్థితి, జాతకం — మరియు రివ్యూకు పంపని ఏ ఫోటో అయినా. బ్యాడ్జ్‌లు ప్రొఫైల్ పేజీలో ఆ వివరాల పక్కన, match cards లో చిన్న గుర్తుగా కనిపిస్తాయి.")}
        </p>
      </section>

      {/* The selfie card is the control a rejection email has to reach. It carries an id
          so a link can land on it, and the id is on the element that holds both the
          reason and the upload button, not on the page. */}
      <section id="verify-selfie" tabIndex={-1} className="mt-4 scroll-mt-24 rounded-2xl border border-gold/30 card-shadow bg-gradient-to-br from-emerald-50 to-white p-6 focus:outline-none focus:ring-2 focus:ring-maroon">
        <div className="flex flex-col sm:flex-row items-center gap-6">
          <div className="relative shrink-0">
            <div className="w-28 h-28 rounded-full bg-white border-4 border-maroon/20 flex items-center justify-center text-5xl"><UserRound className="h-14 w-14 text-maroon" aria-hidden="true" focusable="false" /></div>
            <div aria-hidden="true" className={`absolute -bottom-1 -right-1 w-10 h-10 rounded-full flex items-center justify-center text-xl border-4 border-white ${status === "approved" ? "bg-emerald-500 text-white" : status === "rejected" ? "bg-rose-100 text-rose-800" : "bg-amber-100 text-amber-900"}`}>{status === "approved" ? <CircleCheck className="h-5 w-5" aria-hidden="true" focusable="false" /> : status === "rejected" ? <CircleAlert className="h-5 w-5" aria-hidden="true" focusable="false" /> : <Clock3 className="h-5 w-5" aria-hidden="true" focusable="false" />}</div>
          </div>
          <div className="flex-1 text-center sm:text-left">
            <div className="font-bold text-[16px]"><Duo en="Verify the profile using the below option:" te="కింది విధంగా ప్రొఫైల్ వెరిఫై చేయండి:" /></div>
            {status === "approved" ? (
              <div className="mt-3 rounded-xl bg-emerald-100 border border-emerald-300 p-3 font-bold text-emerald-900 text-[13px]">
                <CircleCheck className="mr-1 inline-block h-4 w-4 align-text-bottom" aria-hidden="true" focusable="false" /><Duo en="Selfie review status recorded on your profile." te="సెల్ఫీ రివ్యూ స్టేటస్ మీ ప్రొఫైల్‌లో రికార్డ్ అయింది." />
              </div>
            ) : status === "pending" ? (
              <div className="mt-3 rounded-xl bg-amber-50 border border-amber-300 p-3 text-[13px] telugu">
                <Clock3 className="mr-1 inline-block h-4 w-4 align-text-bottom" aria-hidden="true" focusable="false" /><b>{duo("Selfie under review", "సెల్ఫీ రివ్యూలో ఉంది")}</b> — {duo("you get the badge once admin approves", "అడ్మిన్ ఆమోదించగానే బ్యాడ్జ్ వస్తుంది")}
                <button type="button" aria-label={te ? "రివ్యూ స్టేటస్‌ను మళ్లీ చెక్ చేయండి" : "Refresh review status"} onClick={() => void load()} className="ml-2 font-bold text-maroon underline"><RefreshCw className="h-4 w-4" aria-hidden="true" focusable="false" /></button>
              </div>
            ) : (
              <>
                {status === "rejected" ? <p role="status" className="mt-3 rounded-xl border border-rose-200 bg-rose-50 p-3 text-[13px] text-rose-900">
                  {te ? "సెల్ఫీ approve కాలేదు. మళ్లీ పంపండి." : "Selfie was not approved. Please submit another image."}{selfieReason ? ` ${selfieReason}` : ""}
                </p> : null}
                <input aria-label={te ? "సెల్ఫీ ఎంచుకోండి" : "Choose selfie"} ref={fileRef} type="file" accept="image/*" capture="user" className="hidden"
                  onChange={(e) => void upload(e.target.files?.[0])} />
                <button disabled={busy || !sessionReady || !tsapId} onClick={() => fileRef.current?.click()}
                  className="mt-3 w-full rounded-xl border-2 border-maroon/40 bg-white p-3 flex items-center gap-3 hover:border-maroon disabled:opacity-50 text-left">
                  <Camera className="h-6 w-6 shrink-0" aria-hidden="true" focusable="false" />
                  <span className="flex-1">
                    <span className="block font-bold text-[14px]"><Duo en="Verify with a live selfie" te="లైవ్ సెల్ఫీతో వెరిఫై చేయండి" /></span>
                    <span className="block text-[12px] text-gray-600 telugu">
                      {busy ? duo("Validating… please wait", "పరిశీలిస్తున్నాం…") : duo("Take a selfie and verify yourself", "సెల్ఫీ తీసి మిమ్మల్ని వెరిఫై చేయండి")}
                    </span>
                  </span>
                  <span className="text-maroon text-xl">›</span>
                </button>
              </>
            )}
            {!tsapId ? (
              <p className="mt-2 text-[12px] text-amber-700"><CircleAlert className="mr-1 inline-block h-3 w-3 align-text-bottom" aria-hidden="true" focusable="false" />{duo("verify after login/register", "లాగిన్/రిజిస్టర్ అయ్యాక వెరిఫై చేయండి")}</p>
            ) : null}
            {msg ? <p className="mt-2 text-[13px] font-medium text-maroon telugu">{msg}</p> : null}
          </div>
        </div>
        <p className="mt-4 text-[11px] text-gray-500 telugu">
          {duo("Uploads receive technical checks and a separate staff review. A recorded check does not verify every profile detail or guarantee responses.",
               "అప్‌లోడ్‌లకు సాంకేతిక తనిఖీలు, వేరుగా staff రివ్యూ ఉంటాయి. నమోదైన తనిఖీ అన్ని profile వివరాలను నిర్ధారించదు; స్పందనలకూ హామీ కాదు.")}
        </p>
      </section>

      {/* 🧾 WAVE 43 — what is recorded, what is not, and what to do next */}
      <VerificationProgress tsapId={tsapId} />

      {/* 🎓 Multi-Badge Credential Verification (Decoupled from Phone OTP) */}
      <section className="mt-6 rounded-2xl border border-gold/30 bg-white p-5 space-y-4">
        <div>
          <h2 className="text-[16px] font-extrabold text-maroon">
            <ShieldCheck className="mr-1 inline-block h-4 w-4 align-text-bottom" aria-hidden="true" focusable="false" /><Duo en="Independent Verification Badges (No Phone OTP Required)" te="స్వతంత్ర వెరిఫికేషన్ బ్యాడ్జ్‌లు (ఫోన్ OTP అవసరం లేదు)" />
          </h2>
          <p className="mt-1 text-[12px] text-gray-600 telugu">
            {te
              ? "ప్రతి బ్యాడ్జ్‌ను మా సిబ్బంది విడివిడిగా రివ్యూ చేసి నమోదు చేస్తారు. మేము కృత్రిమ స్కోరు ఇవ్వము, పూర్తి ఆధార్/PAN నంబర్లను భద్రపరచము. ఫోన్ OTP వేరే తనిఖీ: ఈ బ్యాడ్జ్‌లకు అది అవసరం లేదు, బ్యాడ్జ్ ఉన్నా ఫోన్ నంబర్ నిర్ధారణ అయినట్లు కాదు."
              : "Each badge is recorded after a separate review by our staff. Mana Vivaha never calculates synthetic trust scores and never stores full Aadhaar/PAN numbers in plaintext. The phone OTP is a separate check: these badges do not depend on it, and holding one never confirms a phone number."}
          </p>
        </div>

        <div className="grid sm:grid-cols-2 gap-3 text-[12px]">
          {[
            { icon: "photo", en: "Profile Photo Review", te: "ప్రొఫైల్ ఫోటో రివ్యూ", descEn: "Moderated before public display.", descTe: "పబ్లిక్‌గా చూపే ముందు మాన్యువల్ రివ్యూ." },
            { icon: "selfie", en: "Live Selfie Match", te: "లైవ్ సెల్ఫీ సరిపోలిక", descEn: "Compared against your uploaded profile photo.", descTe: "మీ ప్రొఫైల్ ఫోటోతో సరిపోల్చి పరిశీలిస్తారు." },
            { icon: "education", en: "Education Credential", te: "విద్యా అర్హత బ్యాడ్జ్", descEn: "University/degree summary reviewed by staff.", descTe: "డిగ్రీ/కళాశాల వివరాల మాన్యువల్ రివ్యూ." },
            { icon: "employment", en: "Employment / Profession", te: "ఉద్యోగం / వృత్తి బ్యాడ్జ్", descEn: "Employer or business proof reviewed by staff.", descTe: "ఉద్యోగ లేదా వ్యాపార వివరాల రివ్యూ." },
          ].map((item) => (
            <div key={item.en} className="rounded-xl border border-gold/25 bg-cream p-3">
              <div className="font-bold text-ink"><VerificationIcon name={item.icon} />{te ? item.te : item.en}</div>
              <div className="mt-0.5 text-[11px] text-gray-600">{te ? item.descTe : item.descEn}</div>
            </div>
          ))}
        </div>

        {sessionReady && tsapId ? (
          <div className="border-t border-gold/25 pt-4 space-y-3">
            <div className="font-bold text-[13px] text-maroon">
              {te ? "పత్రాల రివ్యూ రిక్వెస్ట్ పంపండి" : "Submit Education / Employment / Masked ID for Staff Review"}
            </div>
            {badges.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {badges.map((b: any) => (
                  <span key={b.badge_type} className="rounded-full bg-emerald-50 border border-emerald-300 px-2.5 py-1 text-[11px] font-bold text-emerald-900">
                    <VerificationIcon name={b.badge_type} />{verificationLabel(te ? b.label_te : b.label_en)}
                  </span>
                ))}
              </div>
            )}
            <div className="grid sm:grid-cols-2 gap-2">
              <select
                value={credType}
                onChange={(e) => setCredType(e.target.value)}
                aria-label={te ? "బ్యాడ్జ్ రకం" : "Badge type"}
                className="input-mobile text-[13px]"
              >
                <option value="education">{te ? "విద్య (Education)" : "Education Credential"}</option>
                <option value="employment">{te ? "ఉద్యోగం (Employment)" : "Employment / Profession"}</option>
                <option value="government_id">{te ? "గవర్నమెంట్ ID (చివరి 4 అంకెలు మాత్రమే)" : "Government ID (last 4 digits only)"}</option>
              </select>
              <input
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
                placeholder={te ? "ఉదా: B.Tech సర్టిఫికెట్ / ఆఫర్ లెటర్ / ఓటర్ ID" : "E.g. B.Tech Degree / Employer ID"}
                aria-label={te ? "డాక్యుమెంట్ రకం" : "Document type"}
                className="input-mobile text-[13px]"
              />
            </div>
            <div className="flex flex-col sm:flex-row gap-2">
              <input
                value={credSummary}
                onChange={(e) => setCredSummary(e.target.value)}
                placeholder={te ? "వివరాలు (పూర్తి ID నంబర్ రాయవద్దు)…" : "Institution / employer summary (never enter full ID numbers)…"}
                aria-label={te ? "వెరిఫికేషన్ వివరాలు" : "Credential summary"}
                className="input-mobile flex-1 text-[13px]"
              />
              <button
                type="button"
                disabled={busy}
                onClick={() => void submitCredential()}
                className="rounded-xl bg-maroon px-4 py-2.5 text-[12px] font-bold text-white disabled:opacity-50 shrink-0"
              >
                {te ? "రివ్యూకి పంపు" : "Submit for Review"}
              </button>
            </div>
            {submissions.length > 0 && (
              <div className="space-y-1.5 pt-1">
                {submissions.map((s: any) => (
                  <div key={s.id} className="rounded-xl bg-cream px-3 py-2 text-[11px] flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-maroon uppercase shrink-0">{s.badge_type}</span>
                    <span className="text-gray-600 min-w-0 flex-1 truncate">{s.document_type || "—"}</span>
                    <span className="rounded-full bg-white border border-gold/40 px-2 py-0.5 font-bold shrink-0">{s.status}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
          <div className="rounded-xl bg-amber-50 border border-amber-200 p-3 flex flex-wrap items-center justify-between gap-2 text-[12px]">
            <span className="text-amber-900 font-medium">
              {te ? "మీ ప్రొఫైల్ వెరిఫికేషన్ ప్రారంభించడానికి లాగిన్ లేదా ఉచిత రిజిస్టర్ చేయండి." : "Sign in or register free to submit verification items for your profile."}
            </span>
            <div className="flex gap-2">
              <Link href="/login" className="rounded-lg border border-maroon px-3 py-1.5 font-bold text-maroon">{te ? "లాగిన్" : "Sign In"}</Link>
              <Link href="/register" className="rounded-lg bg-maroon px-3 py-1.5 font-bold text-white">{te ? "ఉచిత రిజిస్టర్" : "Register Free"}</Link>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
