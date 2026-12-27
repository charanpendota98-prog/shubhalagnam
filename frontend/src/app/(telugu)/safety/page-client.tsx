"use client";
import "@/components/trust-workspace.css";
import ListStatusAnnouncer from "@/components/ListStatusAnnouncer";
import SceneStage from "@/components/SceneStage";
import { memberScene } from "@/lib/wedding-scenes";

/**
 * /safety — TRUST & SAFETY CENTER (Telugu)
 * ========================================
 * 1. Safety tips (advance money scam, public meeting, video call verify)
 * 2. 🚩 Report form (fake profile / advance money / harassment / wrong photo / married / spam)
 * 3. 🚫 Block list manage
 * 4. ✅ Verification levels (phone → photo → ID) + next step
 * 5. Moderation queue preview (admin) — high severity mundu
 */
import { useCallback, useEffect, useRef, useState } from "react";
import AuthGate from "@/components/AuthGate";
import { Duo, duo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import { authHeaders } from "@/lib/api";
import { useSession } from "@/lib/auth";
import Link from "@/components/LocaleLink";
import ScamGuide from "@/components/ScamGuide";
import { VerificationIcon, verificationLabel } from "@/components/VerificationIcon";
import { Flag, Ban, ShieldCheck, LockKeyhole, UserRoundCheck, Lightbulb, CircleCheck, Camera, Scale, ThumbsUp, Banknote, House, Smartphone, FileText } from "lucide-react";

const TIP_ICONS = { "💰": Banknote, "📸": Camera, "🏠": House, "📱": Smartphone, "📄": FileText, "🚫": Ban };
function TipIcon({ icon }: { icon: string }) {
  const Icon = TIP_ICONS[icon as keyof typeof TIP_ICONS] || ShieldCheck;
  return <Icon className="inline-block h-4 w-4 align-text-bottom mr-1" aria-hidden="true" focusable="false" />;
}

type Tip = { icon: string; title: string; title_en?: string; telugu: string; en?: string };
type Cat = { key: string; en: string; te: string; severity: string; desc: string };

export default function SafetyPage({ initialTips = [], initialCategories = [], initialReadState = "ok", faith = "" }: { initialTips?: Tip[]; initialCategories?: Cat[]; initialReadState?: "ok" | "degraded"; faith?: string } = {}) {
  const { lang } = useLang();
  const te = lang === "te";
  // Server-rendered tips arrive with the first HTML; the fetch below only fills them in
  // when the page was served without them (backend unreachable at render time).
  const [tips, setTips] = useState<Tip[]>(initialTips);
  /* Whether the safety content could be read at all. The server's answer arrives as a prop;
     the client fetch below moves it either way. It exists so an empty list is never the whole
     story: "degraded" renders a sentence, "ok" with an empty list is a real answer. */
  const [readState, setReadState] = useState<"ok" | "degraded">(initialReadState === "degraded" ? "degraded" : "ok");
  const [needsLogin, setNeedsLogin] = useState(false);
  // Server-rendered when the read succeeded, so the chooser is populated in the bytes; the
  // client fetch still replaces it when the backend answers later.
  const [cats, setCats] = useState<Cat[]>(initialCategories);
  const [levels, setLevels] = useState<{ level: string; telugu: string }[]>([]);
  const [report, setReport] = useState({ target_id: "", category: "fake_profile", detail: "" });
  const { tsapId, authenticated, ready: sessionReady } = useSession();
  const myId = authenticated ? tsapId : "";
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [blockBusy, setBlockBusy] = useState(false);
  const blockPending = useRef(false);
  const [blockList, setBlockList] = useState<{ owner: string; state: "loading" | "ready" | "error"; items: { blocked: string; at?: string }[] }>({ owner: "", state: "loading", items: [] });
  const blockReadSequence = useRef(0);
  const accountRef = useRef(myId);
  const blocks = blockList.owner === myId ? blockList.items : [];
  const blockReadState = blockList.owner === myId ? blockList.state : "loading";
  const [verify, setVerify] = useState<any>(null);
  const [badges, setBadges] = useState<any[]>([]);
  const [appeals, setAppeals] = useState<any[]>([]);
  const [appealSla, setAppealSla] = useState<any>(null);
  const [appealReason, setAppealReason] = useState("");
  // What happened to the member's own reports. Status and outcome only; the
  // staff note stays internal.
  const [myReports, setMyReports] = useState<{ owner: string; state: "loading" | "ready" | "error"; items: any[] }>({ owner: "", state: "loading", items: [] });
  const reportReadSequence = useRef(0);

  const load = useCallback(async () => {
    try {
      const response = await fetch("/api/safety/tips", { cache: "no-store" });
      if (!response.ok) throw new Error("safety tips unavailable");
      const s = await response.json();
      /* The same shape rule the server read uses (lib/safety-content.mjs): a payload without
         both arrays is a read we could not understand, not an answer that there are none. */
      if (!Array.isArray(s?.tips) || !Array.isArray(s?.report_categories)) throw new Error("unreadable safety payload");
      if (s.tips.length) setTips(s.tips);
      setCats(s.report_categories);
      setLevels(s.verify_levels || []);
      setReadState("ok");
    } catch {
      /* A failed read is a state, not a silence: without this the tips box said "Loading…"
         forever and the chooser stayed empty with nothing saying why. */
      setReadState("degraded");
    }
  }, []);

  useEffect(() => {
    load();
    const t = new URLSearchParams(window.location.search).get("target");
    if (t) setReport((r) => ({ ...r, target_id: t.toUpperCase() }));
  }, [load]);

  const loadBlocks = useCallback(async (id: string) => {
    const sequence = ++blockReadSequence.current;
    setBlockList((previous) => ({ owner: id, state: "loading", items: previous.owner === id ? previous.items : [] }));
    const current = () => sequence === blockReadSequence.current && accountRef.current === id;
    try {
      const response = await fetch(`/api/blocks/${encodeURIComponent(id)}`, { headers: authHeaders(), credentials: "same-origin", cache: "no-store" });
      if (response.status === 401 && current()) setNeedsLogin(true);
      if (!response.ok) throw new Error("Block list unavailable");
      const data = await response.json();
      if (!data || !Array.isArray(data.items) || !data.items.every((item: unknown) => typeof item === "object" && item !== null && "blocked" in item && typeof item.blocked === "string" && item.blocked.trim().length > 0)) throw new Error("Invalid block list");
      if (current()) { setNeedsLogin(false); setBlockList({ owner: id, state: "ready", items: data.items }); }
    } catch {
      if (current()) setBlockList((previous) => ({ owner: id, state: "error", items: previous.owner === id ? previous.items : [] }));
    }
  }, []);

  const loadMyReports = useCallback(async (id: string) => {
    const sequence = ++reportReadSequence.current;
    setMyReports((previous) => ({ owner: id, state: "loading", items: previous.owner === id ? previous.items : [] }));
    const current = () => sequence === reportReadSequence.current && accountRef.current === id;
    try {
      const response = await fetch(`/api/reports/mine?tsap_id=${encodeURIComponent(id)}`, { headers: authHeaders(), credentials: "same-origin", cache: "no-store" });
      if (response.status === 401 && current()) setNeedsLogin(true);
      if (!response.ok) throw new Error("Reports unavailable");
      const data = await response.json();
      if (!data || !Array.isArray(data.items)) throw new Error("Invalid report list");
      if (current()) setMyReports({ owner: id, state: "ready", items: data.items });
    } catch {
      if (current()) setMyReports((previous) => ({ owner: id, state: "error", items: previous.owner === id ? previous.items : [] }));
    }
  }, []);

  const loadMine = useCallback(async (id: string) => {
    if (!id) return;
    const blockRequest = loadBlocks(id);
    void loadMyReports(id);
    try {
      const [v, bg, ap]: any[] = await Promise.all([
        fetch(`/api/verification/${encodeURIComponent(id)}`, { headers: authHeaders(), credentials: "same-origin" }).then((r) => r.ok ? r.json() : {}),
        fetch(`/api/verification/${encodeURIComponent(id)}/badges`, { headers: authHeaders(), credentials: "same-origin" }).then((r) => r.ok ? r.json() : {}),
        fetch(`/api/safety/appeals/${encodeURIComponent(id)}`, { headers: authHeaders(), credentials: "same-origin" }).then((r) => r.ok ? r.json() : {}),
      ]);
      if (accountRef.current !== id) return;
      setVerify(v.level ? v : null);
      setBadges(bg.badges || []);
      setAppeals(ap.appeals || ap.items || []);
      if (ap.sla) setAppealSla(ap.sla);
    } catch { /* Other panels must not hide the independent block-list result. */ }
    finally { await blockRequest; }
  }, [loadBlocks]);

  useEffect(() => {
    accountRef.current = myId;
    if (myId) { setNeedsLogin(false); void loadMine(myId); }
    else { ++blockReadSequence.current; setBlockList({ owner: "", state: "loading", items: [] }); }
    return () => { accountRef.current = ""; ++blockReadSequence.current; };
  }, [myId, loadMine]);

  const submitReport = async () => {
    if (!sessionReady) return;
    if (!myId) {
      setNeedsLogin(true);
      setMsg({ ok: false, text: te ? "Report పంపడానికి ముందు మీ ఖాతా‌లో లాగిన్ అవ్వండి." : "Please sign in to your account before submitting a report." });
      return;
    }
    if (!report.target_id.trim()) { setMsg({ ok: false, text: te ? "ఎవరిని రిపోర్ట్ చేయాలి — ప్రొఫైల్ ID ఇవ్వండి" : "Whom to report — enter Profile ID" }); return; }
    setBusy(true);
    try {
      const r = await fetch("/api/report", {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({ ...report, reporter_id: myId }),
      });
      if (r.status === 401) { setNeedsLogin(true); setBusy(false); return; }
      const d = await r.json();
      if (d.success) {
        setMsg({ ok: true, text: (d.auto_hidden ? "🚨 Multi-reporter safety hold triggered for review. " : "") + (d.ack_telugu || "Report recorded for review.") });
        setReport({ target_id: "", category: "fake_profile", detail: "" });
        loadMine(myId);
      } else {
        setMsg({ ok: false, text: d.detail || (te ? "Report పంపలేదు" : "Report not sent") });
      }
    } catch { setMsg({ ok: false, text: te ? "నెట్‌వర్క్ సమస్య — మళ్లీ ప్రయత్నించండి" : "Network problem — retry" }); }
    setBusy(false);
  };

  const changeBlock = async (blocked: string, remove: boolean) => {
    if (!sessionReady) return;
    if (!myId) { setNeedsLogin(true); return; }
    if (blockPending.current) return;
    blockPending.current = true; setBlockBusy(true); setMsg(null);
    try {
      const r = await fetch(remove ? "/api/unblock" : "/api/block", {
        method: "POST", headers: authHeaders(), credentials: "same-origin",
        body: JSON.stringify({ owner: myId, blocked, ...(remove ? {} : { reason: "safety" }) }),
      });
      if (r.status === 401) { setNeedsLogin(true); return; }
      const d = await r.json();
      const ok = r.ok && d.success === true;
      const fallback = remove
        ? (te ? "అన్‌బ్లాక్ చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "Could not save the unblock. Please retry.")
        : (te ? "Block మార్పు సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Could not save the block. Please retry.");
      setMsg({ ok, text: ok ? (d.message_telugu || (remove ? "Profile unblocked." : "Profile blocked.")) : (typeof d.detail === "string" ? d.detail : fallback) });
      if (ok) await loadMine(myId);
    } catch {
      setMsg({ ok: false, text: te ? "Block మార్పును కన్ఫర్మ్ చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "Could not confirm the block change. Please retry." });
    } finally { blockPending.current = false; setBlockBusy(false); }
  };
  const doBlock = (blocked: string) => changeBlock(blocked, false);
  const doUnblock = (blocked: string) => changeBlock(blocked, true);

  const requestVerify = async (kind: string) => {
    if (!sessionReady) return;
    if (!myId) { setNeedsLogin(true); return; }
    const r = await fetch("/api/verify/request", {
      method: "POST",
      headers: authHeaders(),
      credentials: "same-origin",
      body: JSON.stringify({ tsap_id: myId, kind }),
    });
    if (r.status === 401) { setNeedsLogin(true); return; }
    const d = await r.json();
    setMsg({ ok: !!d.success, text: d.message_telugu || d.detail || "" });
    loadMine(myId);
  };

  const submitAppeal = async () => {
    if (!sessionReady) return;
    if (!myId) { setNeedsLogin(true); return; }
    if (appealReason.trim().length < 10) {
      setMsg({ ok: false, text: te ? "మినిమమ్ 10 అక్షరాలలో వివరాలు రాయండి." : "Please describe your appeal in at least 10 characters." });
      return;
    }
    setBusy(true);
    try {
      const r = await fetch("/api/safety/appeal", {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({ tsap_id: myId, reason: appealReason }),
      });
      if (r.status === 401) { setNeedsLogin(true); setBusy(false); return; }
      const d = await r.json();
      if (r.ok && d.success) {
        setAppealReason("");
        setMsg({ ok: true, text: te ? d.message_telugu : d.message_en });
        loadMine(myId);
      } else {
        setMsg({ ok: false, text: d.detail || "Appeal could not be submitted." });
      }
    } catch {
      setMsg({ ok: false, text: "Network problem — retry" });
    }
    setBusy(false);
  };

  const sev = (s: string) => s === "high" ? "bg-rose-100 text-rose-800 border-rose-300"
    : s === "medium" ? "bg-amber-100 text-amber-800 border-amber-300" : "bg-gray-100 text-gray-700 border-gray-300";

  return (
    <div className="mv-trust-workspace min-h-dvh bg-cream pb-36">
      <section className="relative isolate">
        <SceneStage
          /* The member's own community's frame when the server knew it; this page's neutral still
             for a guest, an undeclared member, or a session the backend could not confirm. */
          scene={memberScene(faith, "detail-safety")}
          eyebrow="Trust & Safety • మన వివాహ"
          title={<Duo en="Your safety is our responsibility" te="మీ భద్రత మా బాధ్యత" />}
          lead={
            te ? <>సందేహాస్పద ప్రొఫైల్‌ను రిపోర్ట్ చేయండి లేదా బ్లాక్ చేయండి. బ్యాడ్జ్‌లు నమోదైన పరిశీలన వివరాలను మాత్రమే చూపిస్తాయి; వ్యక్తి నిజమైనవారని హామీ ఇవ్వవు. In-app chat లేదు; spam లేదా మోసం జరగవని హామీ ఇవ్వలేం.</> : <>Report or block a profile if something seems wrong. Badges show recorded review evidence, not a guarantee that a person is genuine. There is no in-app chat; spam or fraud can still occur.</>
          }
          actions={
            <>
              <span className="mv-stage__chip"><LockKeyhole className="inline-block h-3 w-3 align-text-bottom mr-1" aria-hidden="true" focusable="false" />{te ? "గోప్యంగా ఇచ్చిన ఫిర్యాదులు" : "Confidential reports"}</span>
              <span className="mv-stage__chip"><UserRoundCheck className="inline-block h-4 w-4 shrink-0 align-text-bottom mr-1" aria-hidden="true" focusable="false" />{te ? "మాన్యువల్ రివ్యూ" : "Human moderation review"}</span>
              <span className="mv-stage__chip"><ShieldCheck className="inline-block h-4 w-4 shrink-0 align-text-bottom mr-1" aria-hidden="true" focusable="false" />{te ? "చాలా మంది ఫిర్యాదు చేస్తే తాత్కాలిక నిలిపివేత" : "Multi-reporter anti-abuse"}</span>
              <Link href="/verify" className="gold-gradient text-maroon font-bold rounded-full px-3 py-1.5">{te ? "ప్రొఫైల్ వెరిఫికేషన్ →" : "Verify Profile →"}</Link>
            </>
          }
        />
      </section>

      <div className="max-w-5xl mx-auto px-4 py-6 space-y-5">
        {needsLogin && (
          <AuthGate note={te ? "Report, Block, మరియు మోడరేషన్ అప్పీల్ కోసం లాగిన్ అవసరం." : "Sign in to report, block, or submit a moderation appeal."} />
        )}
        {/* A stable handle for the action feedback. It used to be found by a bare
            getByRole("status") until this page grew its own status regions for the
            block-list and reports reads; the bare query then resolved to three
            elements and the assertion failed on strict mode before it compared any
            text. The element did not change; the handle is new. */}
        {msg && (
          <div role="status" aria-live="polite" data-testid="safety-action-feedback" className={`rounded-2xl px-4 py-3 text-[13px] border whitespace-pre-line ${msg.ok ? "bg-emerald-50 border-emerald-200 text-emerald-900" : "bg-rose-50 border-rose-200 text-rose-900"}`}>
            {msg.text}
          </div>
        )}

        {/* ---- tips ---- */}
        <div className="bg-white rounded-[1.5rem] border border-gold/25 p-5">
          <div className="font-bold text-maroon text-[16px]"><Lightbulb className="inline-block h-4 w-4 shrink-0 align-text-bottom mr-1" aria-hidden="true" focusable="false" />{te ? "భద్రతా సూచనలు" : "Safety tips"}</div>
          <div className="mt-3 grid md:grid-cols-2 gap-3" data-testid="safety-tips">
            {tips.map((t) => (
              <div key={t.title} className="bg-cream rounded-2xl p-3 border border-gold/25">
                {/* The API sends both languages for every tip. The English page renders the
                    English copy; it never falls back to the Telugu, because a Telugu tip on
                    an English page is unreadable to the member who needs it, and a blank card
                    is caught by the test rather than shipped quietly. */}
                <div className="font-bold text-[13px] text-ink"><TipIcon icon={t.icon} />{te ? t.title : (t.title_en || "")}</div>
                <div className={`text-[12px] text-gray-700 mt-1${te ? " telugu" : ""}`}>{te ? t.telugu : (t.en || "")}</div>
              </div>
            ))}
            {!tips.length && (readState === "degraded" ? (
              /* The served bytes say the read failed. data-read-state is the same marker the
                 other degraded surfaces use, so a check can tell this page from a real empty
                 answer without reading the copy. */
              <div role="status" data-read-state="degraded" data-read-surface="safety-tips"
                className="md:col-span-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-[12px] text-rose-900">
                {te ? "భద్రతా సూచనలు ఇప్పుడు లోడ్ కాలేదు. కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి. కింది రిపోర్ట్ ఫారం అలాగే పనిచేస్తుంది."
                    : "The safety tips could not be loaded just now. Please try again in a moment. The report form below still works."}
              </div>
            ) : (
              <div className="text-[12px] text-gray-500">{te ? "Load అవుతుంది…" : "Loading…"}</div>
            ))}
          </div>
        </div>

        <ScamGuide />

        {/* ---- report form ---- */}
        <div className="bg-white rounded-[1.5rem] border border-rose-200 p-5">
          <div className="font-bold text-rose-800 text-[16px] flex items-center gap-2" data-testid="safety-report-title"><Flag className="h-4 w-4 shrink-0" aria-hidden="true" focusable="false" />{te ? "గోప్యంగా రిపోర్ట్ చేయండి" : "Submit a confidential report"}</div>
          <div className="text-[12px] text-gray-600 mt-1">
            {te ? "నకిలీ ప్రొఫైల్ / ముందుగా డబ్బు / వేధింపు / ఫోటో దుర్వినియోగం — మీ ఖాతా‌లో లాగిన్ అయి report చేయండి. రివ్యూ కోసం report మీ ఖాతా Profile ID తో రికార్డ్ అవుతుంది; ఇది అనామక సమర్పణ కాదు." : "Fake profile / advance money / harassment / photo misuse — sign in to report. Your account Profile ID is recorded with the report for moderation review; this is not an anonymous submission."}
          </div>
          <div className="mt-4 grid gap-3 md:grid-cols-[repeat(auto-fit,minmax(320px,1fr))]">
            <div className="md:col-span-1">
              <label htmlFor="safety-target-id" className="text-[12px] font-bold">{te ? "ఎవరిని రిపోర్ట్ చేయాలి? (ప్రొఫైల్ ID)" : "Whom to report? (Profile ID)"}</label>
              <input id="safety-target-id" value={report.target_id} onChange={(e) => setReport({ ...report, target_id: e.target.value.toUpperCase() })}
                placeholder="RED001" className="input-mobile font-mono" aria-label={te ? "ఎవరిని రిపోర్ట్ చేయాలి? (ప్రొఫైల్ ID)" : "Whom to report? (Profile ID)"} />
            </div>
            <div className="md:col-span-1">
              <label htmlFor="safety-account-id" className="text-[12px] font-bold">{te ? "మీ ఖాతా Profile ID" : "Your account Profile ID"}</label>
              <input id="safety-account-id" value={myId} readOnly
                placeholder={sessionReady ? (te ? "ముందు లాగిన్ అవ్వండి" : "Sign in first") : (te ? "ఖాతా చెక్ అవుతోంది…" : "Checking account…")} className="input-mobile font-mono" />
            </div>
            <div className="md:col-span-1">
              <label htmlFor="safety-category" className="text-[12px] font-bold">Category</label>
              <select id="safety-category" value={cats.length ? report.category : ""} onChange={(e) => setReport({ ...report, category: e.target.value })} className="input-mobile" aria-label={te ? "విభాగం" : "Category"}
                {...(cats.length === 0 && readState === "degraded" ? { "data-read-state": "degraded", "data-read-surface": "safety-categories" } : {})}>
                {/* The Telugu option carries the whole description. It used to be cut at forty characters
                    (c.desc.slice(0, 40)), which ended mid-word and lost the rest of the sentence
                    everywhere: the option list, the selected value, and any assistive readout.
                    A native option does not need a shortened label - the list shows the full text
                    and the closed control shows its beginning. */}
                {cats.map((c) => <option key={c.key} value={c.key}>{te ? `${c.te} — ${c.desc}` : c.en}</option>)}
                {/* An empty chooser has to say why it is empty. A real empty answer and a failed
                    read are worded differently; only the failed one carries the marker above. */}
                {cats.length === 0 && (
                  <option value="" disabled>
                    {readState === "degraded"
                      ? (te ? "విభాగాలు లోడ్ కాలేదు — కొద్దిసేపటి తర్వాత మళ్లీ ప్రయత్నించండి" : "Categories could not be loaded — try again in a moment")
                      : (te ? "ఇప్పుడు విభాగాలు ఏమీ లేవు" : "No categories available")}
                  </option>
                )}
              </select>
            </div>
          </div>
          <div className="mt-3">
            <label className="text-[12px] font-bold">{te ? "ఏం జరిగింది? (వివరం — స్క్రీన్‌షాట్లు రుజువుగా పెట్టుకోండి)" : "What happened? (detail — keep screenshots as proof)"}</label>
            <textarea value={report.detail} onChange={(e) => setReport({ ...report, detail: e.target.value })}
              rows={3} placeholder={te ? "ఉదా: ముందుగా ₹5,000 అడిగారు, నమోదు రుసుము అని చెప్పారు…" : "E.g. asked ₹5,000 advance as registration fee…"} className="input-mobile telugu" aria-label={te ? "ఏం జరిగింది" : "What happened"} />
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="button" onClick={submitReport} disabled={busy || !sessionReady}
              className="px-5 py-3 rounded-2xl inline-flex items-center gap-2 bg-rose-700 text-white font-bold text-[13px] disabled:opacity-60">
              {!busy && <Flag className="h-4 w-4 shrink-0" aria-hidden="true" focusable="false" />}{busy ? (te ? "పంపిస్తున్నాం…" : "Sending…") : te ? "రిపోర్ట్ పంపు" : "Send report"}
            </button>
            <button type="button" onClick={() => doBlock(report.target_id)} disabled={!report.target_id || !myId || blockBusy || !sessionReady}
              className="px-5 py-3 rounded-2xl border border-rose-300 text-rose-700 font-bold text-[13px] disabled:opacity-50">
              <Ban className="inline-block h-4 w-4 shrink-0 align-text-bottom mr-1" aria-hidden="true" focusable="false" />{te ? "బ్లాక్ చేయి (వెంటనే)" : "Block now"}
            </button>
          </div>
          {cats.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2">
              {cats.map((c) => (
                <span key={c.key} className={`text-[10px] font-bold px-2 py-1 rounded-full border ${sev(c.severity)}`}>
                  {te ? c.te : c.en} • {c.severity}
                </span>
              ))}
            </div>
          )}
        </div>

        {/* ---- verification + blocks ---- */}
        <div className="grid md:grid-cols-2 gap-4">
          <div className="bg-white rounded-[1.5rem] border border-gold/25 p-5">
            <div className="font-bold text-maroon text-[15px]"><CircleCheck className="inline-block h-4 w-4 shrink-0 align-text-bottom mr-1" aria-hidden="true" focusable="false" />{te ? "మీ వెరిఫికేషన్ బ్యాడ్జ్‌లు" : "Your verification badges"}</div>
            {verify ? (
              <>
                <div className="mt-2 text-[13px] text-gray-700">
                  {te ? "ప్రస్తుత స్టేటస్:" : "Recorded status:"} <b><VerificationIcon name={verify.level} />{verificationLabel(te ? verify.telugu : (verify.english || verify.telugu))}</b>
                </div>
                <div className="mt-1 text-[12px] text-gray-600 telugu">
                  {te ? `తదుపరి అడుగు: ${verify.next_step_telugu}` : `Next step: ${verify.next_step_en || verify.next_step_telugu}`}
                </div>
                {badges.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {badges.map((b: any) => (
                      <span key={b.badge_type} className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-1 text-[11px] font-bold text-emerald-900">
                        <VerificationIcon name={b.badge_type} />{verificationLabel(te ? b.label_te : b.label_en)}
                      </span>
                    ))}
                  </div>
                )}
              </>
            ) : <div className="text-[12px] text-gray-500 mt-2">{te ? "మీ ఖాతా‌లో లాగిన్ అయితే రికార్డ్ అయిన వెరిఫికేషన్ బ్యాడ్జ్‌లు ఇక్కడ కనిపిస్తాయి." : "Sign in to view recorded verification badges on your profile."}</div>}
            <div className="mt-3 flex flex-wrap gap-2">
              <Link href="/verify" className="px-4 py-2 rounded-xl bg-maroon text-white font-bold text-[12px]">
                <Camera className="inline-block h-4 w-4 shrink-0 align-text-bottom mr-1" aria-hidden="true" focusable="false" />{te ? "సెల్ఫీ / విద్య / ఉద్యోగ వెరిఫికేషన్ →" : "Submit Selfie / Education / Employment →"}
              </Link>
              {levels.filter((l) => l.level !== "none" && l.level !== "phone").map((l) => (
                <button key={l.level} type="button" onClick={() => requestVerify(l.level)} disabled={!myId || !sessionReady}
                  className="px-3 py-2 rounded-xl border border-gold/40 text-maroon font-bold text-[12px] disabled:opacity-50">
                  <VerificationIcon name={l.level} />{verificationLabel(l.telugu)}
                </button>
              ))}
            </div>
            <div className="mt-2 text-[11px] text-gray-500">
              {te ? "బ్యాడ్జ్‌లు పంపిన ఆధారాల బృంద రివ్యూను మాత్రమే సూచిస్తాయి; ఇవి సంఖ్యాపరమైన నమ్మక స్కోరు లేదా గుర్తింపు హామీ కావు." : "Badges reflect staff review of submitted evidence only; they are not a numeric trust score or identity guarantee."}
            </div>
          </div>

          <div className="bg-white rounded-[1.5rem] border border-gold/25 p-5">
            <div data-testid="safety-block-list">
            <div className="font-bold text-maroon text-[15px]"><Ban className="inline-block h-4 w-4 shrink-0 align-text-bottom mr-1" aria-hidden="true" focusable="false" />{te ? "మీ బ్లాక్ జాబితా" : "Your block list"}{myId && blockReadState === "ready" ? ` (${blocks.length})` : ""}</div>
            {/* One region for the block-list read, above the loading/error/rows
                branches so it survives the transition. The loading line below
                used to be a role="status" that unmounted when the list arrived,
                so a screen reader user heard the start and never the end. */}
            <ListStatusAnnouncer
              testId="status-safety-blocks"
              state={!myId ? "idle" : blockReadState}
              loading={te ? "మీ బ్లాక్ జాబితా లోడ్ అవుతోంది." : "Loading your block list."}
              loaded={blocks.length === 0
                ? (te ? "బ్లాక్ జాబితా లోడ్ అయింది. ఎవరూ బ్లాక్ చేయలేదు." : "Block list loaded. Nobody is blocked.")
                : (te ? `బ్లాక్ జాబితా లోడ్ అయింది: ${blocks.length}.` : `Block list loaded: ${blocks.length}.`)}
            />
            {!myId ? <div className="text-[12px] text-gray-500 mt-2">{te ? "మీ బ్లాక్ జాబితా చూడటానికి లాగిన్ అవ్వండి." : "Sign in to view your block list."}</div> : <>
              {blockReadState === "loading" && <div className="text-[12px] text-gray-600 mt-2">{te ? "బ్లాక్ జాబితా లోడ్ అవుతోంది…" : "Loading your block list…"}</div>}
              {blockReadState === "error" && <div role="alert" className="text-[12px] text-rose-800 mt-2">{te ? "మీ బ్లాక్ జాబితా లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Your block list could not be loaded. Please retry."}{blocks.length > 0 && <div>{te ? "ఇది ఇంతకు ముందు లోడ్ అయిన list. ప్రస్తుత స్టేటస్ కోసం మళ్లీ ప్రయత్నించండి." : "Showing the last loaded list. Retry to confirm its current state."}</div>}</div>}
              {blockReadState === "ready" && blocks.length === 0 && <div className="text-[12px] text-gray-500 mt-2">{te ? "ఎవరూ block చెయ్యలేదు" : "Nobody blocked"} <ThumbsUp className="inline-block h-3 w-3 align-text-bottom" aria-hidden="true" focusable="false" /></div>}
              <button type="button" onClick={() => void loadBlocks(myId)} disabled={blockReadState === "loading" || blockBusy} className="mt-2 px-3 py-2 rounded-xl border border-gold/40 text-maroon font-bold text-[12px] disabled:opacity-50">{blockReadState === "error" ? (te ? "Block list మళ్లీ ప్రయత్నించండి" : "Retry block list") : (te ? "Block list మళ్లీ లోడ్ చెయ్యి" : "Refresh block list")}</button>
            </>}
            <div className="mt-2 space-y-2">
              {blocks.map((b) => (
                <div key={b.blocked} className="flex items-center gap-2 bg-cream rounded-xl px-3 py-2">
                  <span className="font-mono text-[12px] flex-1">{b.blocked}</span>
                  <span className="text-[10px] text-gray-500">{String(b.at).slice(0, 10)}</span>
                  <button type="button" onClick={() => doUnblock(b.blocked)} disabled={blockBusy || blockReadState !== "ready" || !myId} className="text-[11px] font-bold text-maroon underline disabled:opacity-50 disabled:no-underline">unblock</button>
                </div>
              ))}
            </div>
            </div>
          </div>
        </div>

        <div className="bg-white rounded-[1.5rem] border border-gold/25 p-5">
          <div className="font-bold text-maroon text-[15px]">
            <Flag className="inline-block h-4 w-4 align-text-bottom mr-1" aria-hidden="true" focusable="false" />
            {te ? "మీ ఫిర్యాదులు" : "Your reports"}
            {myId && myReports.owner === myId && myReports.state === "ready" ? ` (${myReports.items.length})` : ""}
          {/* Same shape for the reports read: one region, mounted with the
              panel, carrying both ends. */}
          <ListStatusAnnouncer
            testId="status-safety-reports"
            state={!myId || myReports.owner !== myId ? "idle" : myReports.state}
            loading={te ? "మీ ఫిర్యాదులు లోడ్ అవుతున్నాయి." : "Loading your reports."}
            loaded={myReports.items.length === 0
              ? (te ? "ఫిర్యాదులు లోడ్ అయ్యాయి. ఇంకా ఫిర్యాదులు లేవు." : "Your reports loaded. You have not sent any yet.")
              : (te ? `ఫిర్యాదులు లోడ్ అయ్యాయి: ${myReports.items.length}.` : `Your reports loaded: ${myReports.items.length}.`)}
          />
          </div>
          {!myId ? (
            <div className="text-[12px] text-gray-500 mt-2">{te ? "మీ ఫిర్యాదుల స్థితి చూడటానికి లాగిన్ అవ్వండి." : "Sign in to see what happened to your reports."}</div>
          ) : (
            <>
              <p className="mt-1 text-[12px] text-gray-600">
                {te ? "మీరు పంపిన ఫిర్యాదుల స్థితి మాత్రమే ఇక్కడ కనిపిస్తుంది. సిబ్బంది లోపలి నోట్స్ కనిపించవు." : "Status of the reports you sent. Staff notes stay internal."}
              </p>
              {myReports.owner === myId && myReports.state === "loading" && <div className="text-[12px] text-gray-600 mt-2">{te ? "ఫిర్యాదులు లోడ్ అవుతున్నాయి…" : "Loading your reports…"}</div>}
              {myReports.owner === myId && myReports.state === "error" && <div role="alert" className="text-[12px] text-rose-800 mt-2">{te ? "మీ ఫిర్యాదులు లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Your reports could not be loaded. Please retry."}</div>}
              {myReports.owner === myId && myReports.state === "ready" && myReports.items.length === 0 && <div className="text-[12px] text-gray-500 mt-2">{te ? "ఇంకా ఫిర్యాదులు లేవు." : "No reports yet."}</div>}
              <div className="mt-2 space-y-2">
                {myReports.owner === myId && myReports.state === "ready" && myReports.items.map((r: any) => (
                  <div key={String(r.id)} className="bg-cream rounded-xl px-3 py-2 text-[12px]">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-[11px]">{r.target_id}</span>
                      <span className="font-bold">{te ? (r.category_te || r.category_en) : (r.category_en || r.category)}</span>
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${r.status === "resolved" ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-900"}`}>
                        {r.status === "resolved"
                          ? (te ? "పరిష్కరించబడింది" : "Closed")
                          : (te ? "రివ్యూలో ఉంది" : "In review")}
                      </span>
                      {r.repeat_count > 1 ? <span className="text-[10px] text-gray-500">×{r.repeat_count}</span> : null}
                    </div>
                    <div className="mt-1 text-gray-700">
                      {r.status === "resolved"
                        ? (te ? (r.action_telugu || r.action || "—") : (r.action ? String(r.action).replace(/_/g, " ") : "—"))
                        : (te ? "మా బృందం చూస్తోంది." : "Our team is looking at it.")}
                    </div>
                    <div className="mt-0.5 text-[10px] text-gray-500">
                      {String(r.at || "").slice(0, 10)}
                      {r.resolved_at ? ` → ${String(r.resolved_at).slice(0, 10)}` : ""}
                    </div>
                  </div>
                ))}
              </div>
              <button type="button" onClick={() => myId && void loadMyReports(myId)} disabled={!myId || myReports.state === "loading"}
                className="mt-2 px-3 py-2 rounded-xl border border-gold/40 text-maroon font-bold text-[12px] disabled:opacity-50">
                {te ? "మళ్లీ లోడ్ చెయ్యి" : "Refresh my reports"}
              </button>
            </>
          )}
        </div>

        {/* ---- Member Moderation Appeal ---- */}
        <div className="bg-white rounded-[1.5rem] border border-gold/25 p-5">
          <div className="font-bold text-maroon text-[15px]">
            <Scale className="inline-block h-4 w-4 align-text-bottom mr-1" aria-hidden="true" focusable="false" />{te ? "మాడరేషన్ అప్పీల్ (ప్రొఫైల్ టెంపరరీగా దాచబడితే)" : "Moderation Appeal (if your profile was paused for review)"}
          </div>
          <p className="mt-1 text-[12px] text-gray-600">
            {te
              ? "మీ ప్రొఫైల్ పొరపాటున రివ్యూ కోసం దాచబడిందని భావిస్తే, ఇక్కడ వివరాలు పంపండి. మా బృందం మాన్యువల్‌గా పరిశీలిస్తుంది."
              : "If your profile was placed under review and you want a human moderator to re-check your account, submit an appeal below."}
          </p>
          {/* The published promise, from the same module that runs the clock. */}
          <p data-testid="appeal-sla" className="mt-1 text-[12px] font-bold text-maroon">
            {te
              ? (appealSla?.message_telugu || "ప్రతి ఫిర్యాదు అందినట్టు 24 గంటల్లో తెలియజేస్తాం, 72 గంటల్లో మనిషి చదువుతారు. ప్రతి అప్పీల్‌పై 7 రోజుల్లో నిర్ణయం తెలుస్తుంది.")
              : (appealSla?.message_en || "We acknowledge every report within 24 hours and a person reads it within 72 hours. Every appeal gets a decision within 7 days.")}
          </p>
          <div className="mt-3 flex flex-col sm:flex-row gap-2">
            <input
              value={appealReason}
              onChange={(e) => setAppealReason(e.target.value)}
              placeholder={te ? "మీ అప్పీల్ వివరాలు రాయండి…" : "Explain why your profile should be reinstated…"}
              aria-label={te ? "మాడరేషన్ అప్పీల్ వివరణ" : "Moderation appeal reason"}
              className="input-mobile flex-1"
            />
            <button type="button" onClick={submitAppeal} disabled={busy || !myId || !sessionReady}
              className="px-4 py-2.5 rounded-xl bg-maroon text-white font-bold text-[12px] disabled:opacity-50 shrink-0">
              {te ? "అప్పీల్ పంపండి" : "Submit Appeal"}
            </button>
          </div>
          {appeals.length > 0 && (
            <div className="mt-3 space-y-1.5">
              {appeals.map((ap: any) => (
                <div key={ap.id} className="rounded-xl bg-cream px-3 py-2 text-[12px] flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono font-bold text-maroon">{ap.id}</span>
                  <span className="text-gray-700 flex-1">{ap.reason}</span>
                  <span className="rounded-full border border-gold/40 bg-white px-2.5 py-0.5 text-[11px] font-bold">
                    {ap.status}{ap.resolution ? ` • ${ap.resolution}` : ""}
                  </span>
                  {ap.wait ? (
                    <span
                      data-testid="member-appeal-wait"
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${ap.wait.overdue ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-900"}`}
                    >
                      ⏱ {te ? ap.wait.text_te : ap.wait.text_en}
                      {ap.wait.overdue ? (te ? " — గడువు దాటింది" : " — past the window") : ""}
                    </span>
                  ) : null}
                  <span className="w-full text-[11px] text-gray-600">
                    {te ? (ap.next_step_telugu || "") : (ap.next_step_en || "")}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="text-[11px] text-gray-500 text-center">
{te ? <>అత్యవసరం లేదా పోలీస్ కేసు అయితే వెంటనే 100 కి కాల్ చేయండి • సహాయ కేంద్రంలో ticket పెట్టండి •
          <Ban className="inline-block h-3 w-3 align-text-bottom mr-1" aria-hidden="true" focusable="false" />మా సైట్ మీ సంభాషణల్లో జోక్యం చేసుకోదు — అంగీకారం తర్వాత మీరే నేరుగా మాట్లాడుకుంటారు.</> : <>In an emergency or police case call 100 immediately • Raise a ticket in the Help centre •
          <Ban className="inline-block h-3 w-3 align-text-bottom mr-1" aria-hidden="true" focusable="false" />We stay out of your conversations: after consent you talk directly.</>}
        </div>
      </div>
    </div>
  );
}
