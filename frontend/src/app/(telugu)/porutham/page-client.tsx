"use client";

import "@/components/wedding-tools-workspace.css";

import Link from "@/components/LocaleLink";
import { useCallback, useEffect, useRef, useState } from "react";
import { useLang } from "@/lib/lang";
import Tilt3D from "@/components/Tilt3D";
import HeroBackdrop from "@/components/HeroBackdrop";
import { authHeaders, readApiJson } from "@/lib/api";
import { Lock, Orbit, ScrollText, Upload } from "lucide-react";

type ReviewRecord = {
  id: string;
  kind: "pdf" | "photo" | string;
  status: "pending" | "verified" | "rejected" | string;
  at?: string;
  verified_at?: string;
  note?: string;
};

type AshtakootRow = {
  key: string; label_en: string; label_te: string;
  points: number; max: number;
  inputs_en: string; inputs_te: string; rule_en: string; rule_te: string;
};
type AshtakootResult = {
  available: boolean; status: string;
  label_en?: string; label_te?: string; inputs_en?: string; inputs_te?: string;
  rows: AshtakootRow[]; total?: number | null; computed_out_of?: number;
  omitted: string[]; reason_en?: string; reason_te?: string;
  review_note_en?: string; review_note_te?: string;
};

type JathakamStatus = {
  success?: boolean;
  tsap_id?: string;
  state?: "unavailable" | "pending_review" | "review_recorded" | "rejected" | string;
  calculation_available?: boolean;
  records?: ReviewRecord[];
  message_en?: string;
  message_telugu?: string;
  note_en?: string;
  note_telugu?: string;
};

const COPY = {
  en: {
    eyebrow: "Evidence-first astrology",
    title: "Real Jathakam review — never a guessed horoscope",
    intro: "A star selector or a ten-check table is not a Jathakam. This workspace accepts an owner-uploaded birth-chart document and shows only its review state. It does not invent a lagna, planetary placements, doshas, score, verdict, or marriage prediction.",
    uploadTitle: "Submit your real birth-chart document",
    uploadCopy: "Upload the PDF or clear photo issued for the person whose profile you own. A document is queued for review; uploading it does not certify identity, accuracy, or authenticity.",
    idLabel: "Your Profile ID",
    idPlaceholder: "e.g. MV-1234",
    choose: "Choose a PDF or image",
    upload: "Upload for review",
    loading: "Loading review state…",
    noId: "Enter the Profile ID from your own account, or open this page from My profile.",
    unavailable: "No horoscope document has been submitted for this profile.",
    pending: "Document received. Review is pending. No chart, Jathakam result, dosha result, score, or verdict is shown while the evidence is unverified.",
    recorded: "A document review status is recorded. This is not an authenticity certificate and does not create a complete chart automatically. Ask a qualified astrologer to interpret the original document.",
    rejected: "The submitted document was not accepted for review. No astrology result was generated. Upload a clearer or corrected document only if you are authorised to do so.",
    statusTitle: "Evidence status",
    statusLabel: "Status",
    pendingLabel: "Pending review",
    recordedLabel: "Review recorded",
    rejectedLabel: "Rejected",
    unavailableLabel: "Not submitted",
    uncheckedLabel: "Not checked",
    unchecked: "Enter your own Profile ID to check its document review state. No submission status has been checked yet.",
    failedLabel: "Review state unavailable",
    failed: "The current document review state could not be confirmed. This does not mean no document was submitted. Try checking your own Profile ID again.",
    unknown: "The returned review state is not recognised here. No document or review conclusion can be confirmed.",
    noCalculation: "A reviewed horoscope document is still the authoritative reading. The Ashtakoota calculation below is a traditional check on two fields a member entered, and it defers to a reviewed document whenever one exists.",
    pairTitle: "Compare two Jathakams",
    pairCopy: "The calculation below uses only the birth star and moon sign each member entered. Every koota is shown with the rule it applied, and the result is not a jathakam and not an astrologer's verdict.",
    pairCta: "Open the review workspace",
    trustTitle: "What this protects",
    trust: [
      "Member-entered star or rasi fields remain unverified input, not a horoscope result.",
      "No sample, demo, dummy, fabricated, or inferred chart is shown.",
      "A review status is separate from identity verification and is never a marriage guarantee.",
      "Uploaded documents stay tied to the owner account; do not upload another person’s private document without permission.",
    ],
    account: "Manage this from My profile",
    register: "Create a profile",
    safety: "Read privacy and safety",
    fileTooLarge: "The file must be 8 MB or smaller.",
    chooseFile: "Choose a PDF or image first.",
    uploadError: "The document could not be submitted safely. Please try again.",
    network: "A network problem occurred. Please try again.",
  },
  te: {
    eyebrow: "ఆధారాలపై నిజమైన జ్యోతిషం",
    title: "నిజమైన జాతక రివ్యూ — ఊహించిన జాతకం కాదు",
    intro: "కేవలం నక్షత్రం ఎంచుకోవడం లేదా పది checks చూపించడం జాతకం కాదు. మీ స్వంత ప్రొఫైల్‌కు చెందిన అసలైన జాతక పత్రాన్ని అప్‌లోడ్ చేసి, దాని రివ్యూ స్టేటస్‌ని మాత్రమే ఇక్కడ చూపిస్తాం. లగ్నం, గ్రహస్థానాలు, దోషాలు, స్కోర్, తీర్పు లేదా వివాహ అంచనాను మేము కల్పించము.",
    uploadTitle: "మీ అసలైన జాతక పత్రాన్ని సమర్పించండి",
    uploadCopy: "మీ స్వంత ప్రొఫైల్‌కు చెందిన జాతక PDF లేదా స్పష్టమైన ఫోటోను అప్‌లోడ్ చేయండి. పత్రం రివ్యూ queue లోకి వెళుతుంది; upload చేయడం గుర్తింపు, ఖచ్చితత్వం లేదా నిజత్వానికి సర్టిఫికేట్ కాదు.",
    idLabel: "మీ Profile ID",
    idPlaceholder: "ఉదా: MV-1234",
    choose: "PDF లేదా చిత్రాన్ని ఎంచుకోండి",
    upload: "రివ్యూ కోసం అప్‌లోడ్ చేయండి",
    loading: "రివ్యూ స్టేటస్ లోడ్ అవుతోంది…",
    noId: "మీ ఖాతాలోని Profile ID ఇవ్వండి లేదా My profile నుంచి ఈ పేజీని తెరవండి.",
    unavailable: "ఈ ప్రొఫైల్‌కు జాతక పత్రం ఇంకా సమర్పించలేదు.",
    pending: "పత్రం అందింది. రివ్యూ పెండింగ్‌లో ఉంది. ఆధారం verify అయ్యే వరకు chart, జాతక ఫలితం, dosha, score లేదా తీర్పు చూపించము.",
    recorded: "పత్రం రివ్యూ స్టేటస్ నమోదు అయింది. ఇది authenticity certificate కాదు; పూర్తి chart ను automatic గా తయారు చేయదు. అసలైన పత్రాన్ని అర్హత ఉన్న జ్యోతిష్య నిపుణుడితో పరిశీలించండి.",
    rejected: "సమర్పించిన పత్రం రివ్యూకు అక్సెప్ట్ చేయలేదు. ఏ జ్యోతిష్య ఫలితమూ తయారు చేయలేదు. మీరు అనుమతితో ఉంటే మాత్రమే స్పష్టమైన లేదా సరిచేసిన పత్రాన్ని మళ్లీ పంపండి.",
    statusTitle: "ఆధార స్టేటస్",
    statusLabel: "స్టేటస్",
    pendingLabel: "రివ్యూ పెండింగ్",
    recordedLabel: "రివ్యూ నమోదు అయింది",
    rejectedLabel: "డిక్లైన్ అయింది",
    unavailableLabel: "సమర్పించలేదు",
    uncheckedLabel: "ఇంకా చెక్ చేయలేదు",
    unchecked: "పత్రం రివ్యూ స్టేటస్‌ని చూడటానికి మీ స్వంత Profile ID ఇవ్వండి. సమర్పణ స్టేటస్‌ని ఇంకా చెక్ చేయలేదు.",
    failedLabel: "రివ్యూ స్టేటస్ అందుబాటులో లేదు",
    failed: "ప్రస్తుత పత్రం రివ్యూ స్టేటస్‌ని నిర్ధారించలేకపోయాం. పత్రం సమర్పించలేదని దీని అర్థం కాదు. మీ స్వంత Profile ID తో మళ్లీ ప్రయత్నించండి.",
    unknown: "వచ్చిన రివ్యూ స్టేటస్‌ని ఇక్కడ గుర్తించలేకపోయాం. పత్రం లేదా రివ్యూ నిర్ణయాన్ని నిర్ధారించలేము.",
    noCalculation: "రివ్యూ చేసిన జాతక పత్రమే అధికారికం. కింది అష్టకూట లెక్కింపు ఇద్దరు సభ్యులు నమోదు చేసిన రెండు వివరాలపై సంప్రదాయ పరిశీలన; రివ్యూ చేసిన పత్రం ఉన్నప్పుడు అదే గెలుస్తుంది.",
    pairTitle: "రెండు జాతకాలను పోల్చడం",
    pairCopy: "కింది లెక్కింపు ఇద్దరు సభ్యులు నమోదు చేసిన నక్షత్రం మరియు రాశిని మాత్రమే వాడుతుంది. ప్రతి కూటం తన నియమంతో సహా కనిపిస్తుంది; ఇది జాతకం కాదు, జ్యోతిష్యుల తీర్పు కాదు.",
    pairCta: "రివ్యూ workspace తెరవండి",
    trustTitle: "ఇది ఎందుకు సురక్షితం",
    trust: [
      "సభ్యులు నమోదు చేసిన star లేదా rasi వివరాలు verify కాని input మాత్రమే; జాతక ఫలితం కాదు.",
      "Sample, demo, dummy, fabricated లేదా ఊహించిన chart చూపించము.",
      "రివ్యూ స్టేటస్ గుర్తింపు వెరిఫై కు వేరు; వివాహ హామీ ఎప్పుడూ కాదు.",
      "అప్‌లోడ్ చేసిన పత్రం owner account కు మాత్రమే సంబంధించినది; అనుమతి లేకుండా మరొకరి private document పంపవద్దు.",
    ],
    account: "My profile లో నిర్వహించండి",
    register: "ప్రొఫైల్ సృష్టించండి",
    safety: "గోప్యత మరియు భద్రత చదవండి",
    fileTooLarge: "ఫైల్ 8 MB లేదా అంతకంటే తక్కువగా ఉండాలి.",
    chooseFile: "ముందు PDF లేదా చిత్రాన్ని ఎంచుకోండి.",
    uploadError: "పత్రాన్ని సురక్షితంగా సమర్పించలేకపోయాం. మళ్లీ ప్రయత్నించండి.",
    network: "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి.",
  },
} as const;

type Copy = (typeof COPY)["en"] | (typeof COPY)["te"];

function statusText(state: string | undefined, copy: Copy) {
  if (state === "pending_review") return copy.pendingLabel;
  if (state === "review_recorded") return copy.recordedLabel;
  if (state === "rejected") return copy.rejectedLabel;
  return copy.unavailableLabel;
}

function statusTone(state: string | undefined) {
  if (state === "pending_review") return "border-amber-200 bg-amber-50 text-amber-950";
  if (state === "review_recorded") return "border-sky-200 bg-sky-50 text-sky-950";
  if (state === "rejected") return "border-rose-200 bg-rose-50 text-rose-950";
  return "border-slate-200 bg-slate-50 text-slate-900";
}

export default function PoruthamPageClient() {
  const { lang } = useLang();
  const te = lang === "te";
  const copy = te ? COPY.te : COPY.en;
  const [profileId, setProfileId] = useState("");
  const [status, setStatus] = useState<JathakamStatus | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [statusReadFailed, setStatusReadFailed] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  // Ashtakoota: a traditional calculation from two member-entered fields, shown
  // with its working. It is not a jathakam and it is not a verdict, so the label
  // and the per-koota rows are rendered together and never one without the other.
  const [akBride, setAkBride] = useState("");
  const [akGroom, setAkGroom] = useState("");
  const [ak, setAk] = useState<AshtakootResult | null>(null);
  const [akBusy, setAkBusy] = useState(false);
  const [akError, setAkError] = useState("");

  const runAshtakoot = async () => {
    const bride = akBride.trim().toUpperCase();
    const groom = akGroom.trim().toUpperCase();
    if (!bride || !groom) {
      setAkError(te ? "రెండు ప్రొఫైల్ ఐడీలు ఇవ్వండి." : "Enter both profile IDs.");
      return;
    }
    setAkBusy(true);
    setAkError("");
    setAk(null);
    try {
      const response = await fetch(`/api/porutham?bride=${encodeURIComponent(bride)}&groom=${encodeURIComponent(groom)}`);
      const data = await response.json();
      if (!response.ok) {
        setAkError(te ? "లెక్కింపు అందుబాటులో లేదు. ఐడీలు సరిచూసుకోండి." : "The calculation is not available. Check both profile IDs.");
        return;
      }
      setAk((data?.ashtakoot as AshtakootResult) || null);
    } catch {
      setAkError(te ? "కనెక్షన్ సమస్య. మళ్లీ ప్రయత్నించండి." : "Connection problem. Please try again.");
    } finally {
      setAkBusy(false);
    }
  };
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadStatus = useCallback(async (id: string) => {
    const normalized = id.trim().toUpperCase();
    if (!normalized) {
      setStatus(null);
      return;
    }
    setStatus(null);
    setStatusReadFailed(false);
    setLoading(true);
    try {
      const response = await fetch(`/api/astro/jathakam/${encodeURIComponent(normalized)}`, { headers: authHeaders() });
      const data = await readApiJson<JathakamStatus>(response);
      if (response.ok && data.success) {
        setStatus(data);
        setMessage(null);
      } else {
        setStatusReadFailed(true);
        setStatus(null);
        setMessage({ ok: false, text: data.message_en && !te ? data.message_en : data.message_telugu || copy.noId });
      }
    } catch {
      setStatusReadFailed(true);
      setStatus(null);
      setMessage({ ok: false, text: copy.network });
    } finally {
      setLoading(false);
    }
  }, [copy.network, copy.noId, te]);

  useEffect(() => {
    try {
      const stored = localStorage.getItem("tsap_id") || "";
      if (stored) {
        setProfileId(stored.toUpperCase());
        void loadStatus(stored);
      }
    } catch {
      // Private browsing can reject storage; the manual ID field still works.
    }
  }, [loadStatus]);

  const onIdBlur = () => {
    const normalized = profileId.trim().toUpperCase();
    setProfileId(normalized);
    if (normalized) {
      try { localStorage.setItem("tsap_id", normalized); } catch { /* ignore */ }
      void loadStatus(normalized);
    }
  };

  const upload = async () => {
    const normalized = profileId.trim().toUpperCase();
    if (!normalized) {
      setMessage({ ok: false, text: copy.noId });
      return;
    }
    if (!selectedFile) {
      setMessage({ ok: false, text: copy.chooseFile });
      fileInputRef.current?.focus();
      return;
    }
    if (selectedFile.size > 8 * 1024 * 1024) {
      setMessage({ ok: false, text: copy.fileTooLarge });
      return;
    }
    setBusy(true);
    setMessage(null);
    const form = new FormData();
    form.append("tsap_id", normalized);
    form.append("file", selectedFile);
    try {
      const response = await fetch("/api/astro/jathakam/upload", {
        method: "POST",
        headers: authHeaders(false, false),
        credentials: "same-origin",
        body: form,
      });
      const data = await readApiJson<JathakamStatus & { jathakam_id?: string }>(response);
      if (!response.ok || !data.success) {
        setMessage({ ok: false, text: te ? data.message_telugu || copy.uploadError : data.message_en || copy.uploadError });
      } else {
        setMessage({ ok: true, text: te ? data.message_telugu || copy.pending : data.message_en || copy.pending });
        setSelectedFile(null);
        if (fileInputRef.current) fileInputRef.current.value = "";
        await loadStatus(normalized);
      }
    } catch {
      setMessage({ ok: false, text: copy.network });
    } finally {
      setBusy(false);
    }
  };

  const currentState = status?.state;
  const knownState = ["unavailable", "pending_review", "review_recorded", "rejected"].includes(currentState || "");
  const stateLabel = loading ? copy.loading : !status ? (statusReadFailed ? copy.failedLabel : copy.uncheckedLabel) : !knownState ? copy.failedLabel : statusText(currentState, copy);
  const explanation = loading ? copy.loading : !status ? (statusReadFailed ? copy.failed : copy.unchecked) : !knownState ? copy.unknown : currentState === "pending_review"
    ? copy.pending
    : currentState === "review_recorded"
      ? copy.recorded
      : currentState === "rejected"
        ? copy.rejected
        : copy.unavailable;

  return (
    <div className="mv-wedding-workspace min-h-dvh bg-[#fffaf0] pb-20">
      <Tilt3D />
      <section className="relative isolate overflow-hidden bg-gradient-to-br from-[#5c0822] via-[#7a0c2e] to-[#0f766e] text-white">
        <HeroBackdrop base="hindu-3" />
        <div className="relative z-10 mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14 lg:px-8">
          <span className="inline-flex rounded-full border border-white/25 bg-white/10 px-3 py-1 text-[11px] font-extrabold uppercase tracking-[.16em] text-amber-100"><Orbit aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{copy.eyebrow}</span>
          <h1 className="mt-4 max-w-4xl text-3xl font-black leading-tight sm:text-5xl">{copy.title}</h1>
          <p className="mt-4 max-w-3xl text-sm leading-7 text-white/85 sm:text-base">{copy.intro}</p>
          <div className="mt-5 flex flex-wrap gap-2 text-xs font-bold text-white/90">
            <span className="rounded-full border border-white/20 bg-white/10 px-3 py-2">✓ {te ? "ఆధారం అవసరం" : "Evidence required"}</span>
            <span className="rounded-full border border-white/20 bg-white/10 px-3 py-2">✓ {te ? "కల్పిత జాతకం ఉండదు" : "No fabricated chart"}</span>
            <span className="rounded-full border border-white/20 bg-white/10 px-3 py-2">✓ {te ? "పెండింగ్ స్థితులు పెండింగ్‌లోనే ఉంటాయి" : "Pending states stay pending"}</span>
          </div>
        </div>
      </section>

      <div className="mx-auto grid max-w-6xl gap-5 px-4 py-6 sm:px-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(19rem,.65fr)] lg:px-8 lg:py-8">
        <section className="rounded-[1.75rem] border border-amber-200 bg-white p-5 shadow-[0_18px_55px_rgba(92,8,34,.08)] sm:p-7" aria-labelledby="jathakam-upload-title">
          <div className="flex items-start gap-3">
            <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-amber-50" aria-hidden="true"><ScrollText className="h-6 w-6 text-[#b47b08]" /></span>
            <div>
              <h2 id="jathakam-upload-title" className="text-xl font-extrabold text-[#5c0822] sm:text-2xl">{copy.uploadTitle}</h2>
              <p className="mt-2 text-sm leading-6 text-slate-600">{copy.uploadCopy}</p>
            </div>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-[minmax(0,.8fr)_minmax(0,1.2fr)]">
            <label className="block text-sm font-bold text-slate-800" htmlFor="jathakam-profile-id">
              {copy.idLabel}
              <input
                id="jathakam-profile-id"
                value={profileId}
                onChange={(event) => setProfileId(event.target.value.toUpperCase())}
                onBlur={onIdBlur}
                placeholder={copy.idPlaceholder}
                autoComplete="off"
                className="mt-2 min-h-12 w-full rounded-xl border border-slate-300 bg-white px-3 font-mono text-base outline-none focus:border-[#7a0c2e] focus:ring-2 focus:ring-[#7a0c2e]/20"
              />
            </label>
            <div>
              <label className="block text-sm font-bold text-slate-800" htmlFor="jathakam-file">{copy.choose}</label>
              <input
                ref={fileInputRef}
                id="jathakam-file"
                type="file"
                accept=".pdf,image/jpeg,image/png,image/webp,application/pdf"
                onChange={(event) => { setSelectedFile(event.target.files?.[0] || null); setMessage(null); }}
                className="mt-2 block min-h-12 w-full rounded-xl border border-dashed border-[#c58a9d] bg-rose-50/40 px-3 py-3 text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-[#7a0c2e] file:px-3 file:py-2 file:font-bold file:text-white"
              />
              <p className="mt-2 text-xs text-slate-500">PDF, JPG, PNG or WebP · max 8 MB</p>
              {selectedFile ? <p className="mt-2 break-all text-sm text-slate-700" role="status">{selectedFile.name}</p> : null}
            </div>
          </div>

          <button type="button" onClick={() => void upload()} disabled={busy} className="mt-5 inline-flex min-h-12 w-full items-center justify-center rounded-xl bg-gradient-to-r from-[#5c0822] via-[#7a0c2e] to-[#b47b08] px-5 py-3 text-sm font-extrabold text-white shadow-md transition hover:brightness-105 disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto">
            {busy ? copy.loading : <><Upload aria-hidden="true" className="mr-1.5 inline h-4 w-4" />{copy.upload}</>}
          </button>
          {message ? <p role={message.ok ? "status" : "alert"} className={`mt-4 rounded-xl border p-3 text-sm leading-6 ${message.ok ? "border-emerald-200 bg-emerald-50 text-emerald-900" : "border-rose-200 bg-rose-50 text-rose-900"}`}>{message.text}</p> : null}
        </section>

        <section className={`rounded-[1.75rem] border p-5 shadow-sm sm:p-6 ${statusTone(currentState)}`} data-testid="jathakam-state" aria-labelledby="jathakam-status-title" aria-live="polite">
          <div className="flex items-center justify-between gap-3">
            <h2 id="jathakam-status-title" className="text-lg font-extrabold">{copy.statusTitle}</h2>
            {loading ? <span className="text-xs font-semibold opacity-70">{copy.loading}</span> : null}
          </div>
          <div className="mt-4 rounded-2xl border border-current/15 bg-white/55 p-4">
            <p className="text-[11px] font-extrabold uppercase tracking-[.14em] opacity-70">{copy.statusLabel}</p>
            <p className="mt-1 text-xl font-black">{stateLabel}</p>
            {status?.tsap_id ? <p className="mt-1 font-mono text-xs opacity-70">{status.tsap_id}</p> : null}
          </div>
          <p className="mt-4 text-sm leading-6">{explanation}</p>
          <p className="mt-4 border-t border-current/15 pt-4 text-xs font-semibold leading-5">{copy.noCalculation}</p>
          {status?.records?.length ? (
            <ul className="mt-4 space-y-2 text-xs opacity-80">
              {status.records.slice(0, 3).map((record) => <li key={record.id}>• {record.kind === "pdf" ? "PDF" : "Image"} · {record.id} · {record.at ? new Date(record.at).toLocaleDateString() : ""}</li>)}
            </ul>
          ) : null}
        </section>
      </div>

      <div className="mx-auto grid max-w-6xl gap-5 px-4 sm:px-6 lg:grid-cols-2 lg:px-8">
        <section className="rounded-[1.75rem] border border-slate-200 bg-white p-5 sm:p-6" aria-labelledby="ashtakoot-title">
          <p lang="en" className="text-[11px] font-extrabold uppercase tracking-[.16em] text-[#8b5364]">{te ? "సంప్రదాయ లెక్కింపు" : "Traditional calculation"}</p>
          <h2 id="ashtakoot-title" className="mt-2 text-xl font-extrabold text-[#5c0822]">{te ? "అష్టకూట లెక్కింపు" : "Ashtakoota calculation"}</h2>
          <p className="mt-3 text-sm leading-6 text-slate-600">{copy.pairCopy}</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <label className="block text-xs font-bold text-slate-800" htmlFor="ashtakoot-bride">
              {te ? "వధువు ప్రొఫైల్ ఐడీ" : "Bride profile ID"}
              <input id="ashtakoot-bride" value={akBride} onChange={(event) => setAkBride(event.target.value.toUpperCase())} placeholder="MV..." autoComplete="off" className="mt-1 min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 font-mono text-sm outline-none focus:border-[#7a0c2e] focus:ring-2 focus:ring-[#7a0c2e]/20" />
            </label>
            <label className="block text-xs font-bold text-slate-800" htmlFor="ashtakoot-groom">
              {te ? "వరుడి ప్రొఫైల్ ఐడీ" : "Groom profile ID"}
              <input id="ashtakoot-groom" value={akGroom} onChange={(event) => setAkGroom(event.target.value.toUpperCase())} placeholder="MV..." autoComplete="off" className="mt-1 min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 font-mono text-sm outline-none focus:border-[#7a0c2e] focus:ring-2 focus:ring-[#7a0c2e]/20" />
            </label>
          </div>
          <button type="button" onClick={() => void runAshtakoot()} disabled={akBusy} className="mt-4 inline-flex min-h-11 items-center rounded-xl bg-[#7a0c2e] px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60">
            {akBusy ? (te ? "లెక్కిస్తోంది…" : "Calculating…") : (te ? "లెక్కించండి" : "Calculate")}
          </button>
          {akError ? <p role="alert" className="mt-3 text-sm font-semibold text-rose-700">{akError}</p> : null}

          {ak && ak.available ? (
            <div className="mt-5" role="region" aria-label={te ? "అష్టకూట లెక్కింపు ఫలితం" : "Ashtakoota calculation result"}>
              <p className="rounded-xl bg-amber-50 p-3 text-xs font-semibold leading-5 text-amber-950">{te ? ak.label_te : ak.label_en}</p>
              <p className="mt-2 text-[11px] leading-5 text-slate-600">{te ? ak.inputs_te : ak.inputs_en}</p>
              <table className="mt-3 w-full border-collapse text-left text-[11px]">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th scope="col" className="py-1.5 pr-2 font-bold">{te ? "కూటం" : "Koota"}</th>
                    <th scope="col" className="py-1.5 pr-2 font-bold">{te ? "వాడిన వివరాలు" : "Inputs used"}</th>
                    <th scope="col" className="py-1.5 pr-2 font-bold">{te ? "నియమం" : "Rule applied"}</th>
                    <th scope="col" className="py-1.5 text-right font-bold">{te ? "పాయింట్లు" : "Points"}</th>
                  </tr>
                </thead>
                <tbody>
                  {ak.rows.map((row) => (
                    <tr key={row.key} className="border-b border-slate-100 align-top">
                      <th scope="row" className="py-1.5 pr-2 font-bold text-slate-800">{te ? row.label_te : row.label_en}</th>
                      <td className="py-1.5 pr-2 text-slate-600">{te ? row.inputs_te : row.inputs_en}</td>
                      <td className="py-1.5 pr-2 text-slate-600">{te ? row.rule_te : row.rule_en}</td>
                      <td className="py-1.5 text-right font-mono font-bold text-slate-900">{row.points} / {row.max}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-3 text-sm font-black text-[#5c0822]">
                {te ? `మొత్తం ${ak.total} / ${ak.computed_out_of}` : `Total ${ak.total} of ${ak.computed_out_of}`}
                {ak.omitted.length > 0 ? (te ? ` · లెక్కించలేదు: ${ak.omitted.join(", ")}` : ` · not computed: ${ak.omitted.join(", ")}`) : ""}
              </p>
              <p className="mt-2 text-[11px] leading-5 text-slate-500">{te ? ak.review_note_te : ak.review_note_en}</p>
            </div>
          ) : null}
          {ak && !ak.available ? (
            <p role="status" className="mt-4 rounded-xl bg-slate-50 p-3 text-xs font-semibold leading-5 text-slate-700">{te ? ak.reason_te : ak.reason_en}</p>
          ) : null}
        </section>
        <section className="rounded-[1.75rem] border border-emerald-200 bg-emerald-50/60 p-5 sm:p-6" aria-labelledby="jathakam-trust-title">
          <h2 id="jathakam-trust-title" className="text-xl font-extrabold text-emerald-950">{copy.trustTitle}</h2>
          <ul className="mt-3 space-y-3 text-sm leading-6 text-emerald-950">{copy.trust.map((item) => <li key={item} className="flex gap-2"><span aria-hidden="true">✓</span><span>{item}</span></li>)}</ul>
        </section>
      </div>

      <div className="mx-auto mt-6 flex max-w-6xl flex-wrap gap-3 px-4 sm:px-6 lg:px-8">
        <Link href="/me" className="inline-flex min-h-11 items-center justify-center rounded-xl bg-[#7a0c2e] px-4 py-2.5 text-sm font-bold text-white"><Orbit aria-hidden="true" className="mr-1.5 inline h-4 w-4" />{copy.account}</Link>
        <Link href="/register" className="inline-flex min-h-11 items-center justify-center rounded-xl border border-[#7a0c2e]/25 bg-white px-4 py-2.5 text-sm font-bold text-[#7a0c2e]">{copy.register}</Link>
        <Link href="/safety" className="inline-flex min-h-11 items-center justify-center rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-700"><Lock aria-hidden="true" className="mr-1.5 inline h-4 w-4" />{copy.safety}</Link>
      </div>
    </div>
  );
}
