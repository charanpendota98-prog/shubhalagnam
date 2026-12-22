"use client";

import StatusText from "./StatusText";

import { useCallback, useEffect, useRef, useState } from "react";
import { authHeaders, readApiJson } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { isPublicComplaint, supportTicketsFrom, ticketAckOverdue, ticketAgeHours } from "@/lib/support-tickets";

function validParity(value: any) {
  return value?.success !== false && typeof value?.parity_ok === "boolean" &&
    ["json_count", "sql_count", "active_sessions", "missing_in_sql_count"].every(key =>
      Number.isInteger(value[key]) && value[key] >= 0);
}

export default function EcosystemAdminQueues() {
  const { lang } = useLang();
  const te = lang === "te";
  const [verifs, setVerifs] = useState<any[]>([]);
  const [appeals, setAppeals] = useState<any[]>([]);
  const [sla, setSla] = useState<any>(null);
  const [summary, setSummary] = useState<any>(null);
  const [tickets, setTickets] = useState<any[]>([]);
  const ticketReadEpoch = useRef(0);
  const [ticketRead, setTicketRead] = useState<"loading" | "ready" | "error">("loading");
  const [appointments, setAppointments] = useState<any[]>([]);
  const [parity, setParity] = useState<any>(null);
  const [parityUnavailable, setParityUnavailable] = useState(false);
  const [quarantine, setQuarantine] = useState<any[]>([]);
  const [refunds, setRefunds] = useState<any[]>([]);
  const [holds, setHolds] = useState<any[]>([]);
  const [flags, setFlags] = useState<Record<string, any>>({});
  const [drDrill, setDrDrill] = useState<any>(null);
  const [holdTargetId, setHoldTargetId] = useState("");
  const [holdReason, setHoldReason] = useState("");
  const [aiInput, setAiInput] = useState("");
  const [aiResult, setAiResult] = useState<any>(null);
  const [evTitle, setEvTitle] = useState("");
  const [evCity, setEvCity] = useState("Hyderabad");
  const [evDate, setEvDate] = useState("2027-01-24");
  const [evOrg, setEvOrg] = useState("");
  const [orgSlug, setOrgSlug] = useState("");
  const [orgName, setOrgName] = useState("");
  const [orgCaste, setOrgCaste] = useState("");
  const [replyText, setReplyText] = useState<Record<string, string>>({});
  const [flash, setFlash] = useState("");
  const [replyFailed, setReplyFailed] = useState(false);
  const appealPending = useRef(false);
  const [appealBusy, setAppealBusy] = useState(false);
  const reviewPending = useRef(false);
  const [reviewBusy, setReviewBusy] = useState(false);

  const setAssistEnabled = async (enabled: boolean) => {
    try {
      const r = await fetch("/api/admin/ai-assist/kill-switch", {
        method: "POST", headers: { "Content-Type": "application/json", ...authHeaders(true) },
        credentials: "same-origin",
        body: JSON.stringify({ enabled, reason: enabled ? "Operator enabled advisory triage" : "Instant operator kill-switch" }),
      });
      if (!r.ok) { setFlash(te ? "సహాయక స్టేటస్ మారలేదు. అనుమతులు చెక్ చేసి మళ్లీ ప్రయత్నించండి." : "Assist state was not changed. Check access and try again."); return; }
      if (!enabled) setAiResult(null);
      setFlash(enabled ? (te ? "సలహా సహాయకం ప్రారంభమైంది." : "Assist advisory mode enabled") : (te ? "సహాయకం ఆపేశాం." : "Assist disabled"));
    } catch { setFlash(te ? "నెట్‌వర్క్ సమస్య. సహాయక స్టేటస్ మారిందని నిర్ధారణ లేదు." : "Network problem. Assist state change is not confirmed."); }
  };

  const loadTickets = useCallback(async () => {
    const epoch = ++ticketReadEpoch.current;
    setTicketRead("loading");
    setTickets([]);
    try {
      const response = await fetch("/api/admin/support/tickets?status=open", { headers: authHeaders(true), credentials: "same-origin" });
      const rows = response.ok ? supportTicketsFrom(await readApiJson(response)) : null;
      if (epoch !== ticketReadEpoch.current) return;
      setTickets(rows || []);
      setTicketRead(rows === null ? "error" : "ready");
    } catch {
      if (epoch !== ticketReadEpoch.current) return;
      setTickets([]);
      setTicketRead("error");
    }
  }, []);

  const loadAll = useCallback(async () => {
    const h = authHeaders(true);
    void loadTickets();
    try {
      const [vr, ar, apr, pr, qr, rfr, hlr, flr] = await Promise.all([
        fetch("/api/admin/verification/queue?status=pending_review", { headers: h, credentials: "same-origin" }),
        fetch("/api/admin/appeals?status=pending", { headers: h, credentials: "same-origin" }),
        fetch("/api/admin/appointments?status=requested", { headers: h, credentials: "same-origin" }),
        fetch("/api/admin/identity/reconcile", { headers: h, credentials: "same-origin" }),
        fetch("/api/admin/media/quarantine?status=quarantined", { headers: h, credentials: "same-origin" }),
        fetch("/api/admin/refunds?status=open", { headers: h, credentials: "same-origin" }),
        fetch("/api/admin/legal-holds?status=active", { headers: h, credentials: "same-origin" }),
        fetch("/api/admin/flags", { headers: h, credentials: "same-origin" }),
      ]);
      if (vr.ok) setVerifs((await readApiJson(vr)).items || []);
      if (ar.ok) {
        const appealData = await readApiJson(ar);
        setAppeals(appealData.appeals || []);
        if (appealData.sla) setSla(appealData.sla);
      }
      // Monthly counts come from the backend's own tally of stored rows. Nothing
      // here is typed by hand, and a failed load says so instead of showing zeros.
      try {
        const sr = await fetch("/api/moderation/summary", { headers: h, credentials: "same-origin" });
        const body = sr.ok ? await readApiJson(sr).catch(() => null) : null;
        // A 200 is not a promise of shape: a proxy or an error page can answer with
        // JSON that has no counts in it. Rendering that blindly threw inside the
        // panel and took the whole queue down with it, so an unexpected body is
        // treated as "could not be loaded" rather than trusted.
        const shaped = body && typeof body === "object"
          && body.reports && typeof body.reports === "object"
          && body.appeals && typeof body.appeals === "object";
        setSummary(shaped ? body : { unavailable: true });
      } catch {
        setSummary({ unavailable: true });
      }
      if (apr.ok) setAppointments((await readApiJson(apr)).appointments || []);
      const parityData = pr.ok ? await readApiJson(pr).catch(() => null) : null;
      setParity(validParity(parityData) ? parityData : null);
      setParityUnavailable(pr.status !== 403 && !validParity(parityData));
      if (qr.ok) setQuarantine((await readApiJson(qr)).items || []);
      if (rfr.ok) setRefunds((await readApiJson(rfr)).refunds || []);
      if (hlr.ok) setHolds((await readApiJson(hlr)).holds || []);
      if (flr.ok) setFlags((await readApiJson(flr)).flags || {});
    } catch {
      setParity(null); setParityUnavailable(true);
    }
  }, [loadTickets]);

  useEffect(() => {
    void loadAll();
    return () => { ticketReadEpoch.current++; };
  }, [loadAll]);

  const syncIdentitySql = async () => {
    const r = await fetch("/api/admin/identity/sync", {
      method: "POST",
      headers: authHeaders(true),
      credentials: "same-origin",
    });
    if (r.ok) {
      const d = await readApiJson(r);
      setParity(validParity(d.reconcile) ? d.reconcile : null);
      setParityUnavailable(!validParity(d.reconcile));
      setFlash(`✅ SQL Identity Sync complete (${d.sync?.synced ?? 0} synced)`);
    }
  };

  const reviewBadge = async (recordId: string, decision: "approved" | "rejected") => {
    if (reviewPending.current) return;
    reviewPending.current = true;
    setReviewBusy(true); setFlash(""); setReplyFailed(false);
    try {
      const r = await fetch(`/api/admin/verification/${encodeURIComponent(recordId)}/review`, {
        method: "POST", headers: { ...authHeaders(true), "Content-Type": "application/json" }, credentials: "same-origin",
        body: JSON.stringify({ decision, reason: replyText[recordId] || "" }),
      });
      const data = await readApiJson(r).catch(() => ({}));
      if (!r.ok || data.success !== true) {
        setReplyFailed(true);
        setFlash(typeof data.detail === "string" ? data.detail : (te ? "రివ్యూ సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Review was not saved. Please retry."));
        return;
      }
      setFlash(`✅ Verification ${recordId} → ${decision}`);
      await loadAll();
    } catch {
      setReplyFailed(true);
      setFlash(te ? "రివ్యూ సేవ్ అయ్యిందో కన్ఫర్మ్ చేయలేకపోయాం. మళ్లీ ట్రై చేసే ముందు queue రీలోడ్ చేయండి." : "Could not confirm the review was saved. Reload the queue before retrying.");
    } finally { reviewPending.current = false; setReviewBusy(false); }
  };

  const resolveAppeal = async (appealId: string, outcome: "reinstated" | "upheld") => {
    if (appealPending.current) return;
    appealPending.current = true; setAppealBusy(true); setFlash(""); setReplyFailed(false);
    try {
      const r = await fetch(`/api/admin/appeals/${encodeURIComponent(appealId)}/resolve`, {
        method: "POST", headers: { ...authHeaders(true), "Content-Type": "application/json" },
        credentials: "same-origin", body: JSON.stringify({ outcome, note: replyText[appealId] || "" }),
      });
      const data = await readApiJson(r).catch(() => ({}));
      if (!r.ok || data.success !== true) {
        setReplyFailed(true);
        setFlash(typeof data.detail === "string" ? data.detail : (te ? "అప్పీల్ డిసిషన్ సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Appeal decision was not saved. Please retry."));
        return;
      }
      setFlash(outcome === "reinstated" ? (te ? "ప్రొఫైల్ రీస్టోర్ అయింది." : "Profile restored.") : (te ? "అప్పీల్ డిక్లైన్ అయింది. ప్రస్తుత లిమిట్ అలాగే ఉంది." : "Appeal denied. Existing restriction retained."));
      await loadAll();
    } catch {
      setReplyFailed(true);
      setFlash(te ? "అప్పీల్ డిసిషన్ సేవ్ అయ్యిందో నిర్ధారణ లేదు. మళ్లీ ట్రై చేసే ముందు queue రీలోడ్ చేయండి." : "Could not confirm the appeal decision was saved. Reload the queue before retrying.");
    } finally { appealPending.current = false; setAppealBusy(false); }
  };

  const replyTicket = async (ticketId: string, action: "save_note" | "record_call" | "close_reviewed" = "save_note") => {
    const msg = (replyText[ticketId] || "").trim();
    if (!msg) return;
    setFlash("");
    setReplyFailed(false);
    try {
      const r = await fetch(`/api/admin/support/tickets/${encodeURIComponent(ticketId)}/reply`, {
        method: "POST",
        headers: { ...authHeaders(true), "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ reply: msg, status: "closed", public_action: action }),
      });
      const data = await readApiJson(r);
      if (!r.ok || data.success !== true || data.ticket?.ticket_id !== ticketId) {
        setReplyFailed(true);
        setFlash(te ? "సమాధానం సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Could not confirm the reply was saved. Reload before retrying.");
        return;
      }
      const delivery = data.ticket.reply_delivery?.status;
      if (delivery === "call_recorded") {
        setFlash(te ? "మీరు చేసిన కాల్ వివరాలు సేవ్ అయ్యాయి. టికెట్ తెరిచే ఉంది." : "Call note saved. The ticket remains open.");
      } else if (delivery === "reviewed_no_delivery_claim") {
        setFlash(te ? "చూసినట్టు నమోదు చేసి టికెట్ మూసేశాం. సమాధానం పంపలేదు." : "Closed as reviewed. No message was sent.");
      } else if (delivery === "not_sent") {
        setFlash(te ? "గమనిక సేవ్ అయింది. సమాధానం పంపలేదు." : "Internal note saved. No message was sent.");
      } else {
        setFlash(te ? `✅ సమాధానం సేవ్ అయింది, టికెట్ క్లోజ్ అయింది: ${ticketId}` : `✅ Reply saved and ticket closed: ${ticketId}`);
      }
      void loadAll();
    } catch {
      setReplyFailed(true);
      setFlash(te ? "సమాధానం సేవ్ అయ్యిందో కన్ఫర్మ్ చేయలేకపోయాం. మళ్లీ ట్రై చేసే ముందు టికెట్‌ను రీలోడ్ చేయండి." : "Could not confirm the reply was saved. Reload the ticket before retrying.");
    }
  };

  const updateAppt = async (aptId: string, status: "confirmed" | "completed" | "cancelled") => {
    const r = await fetch(`/api/admin/appointments/${encodeURIComponent(aptId)}/status`, {
      method: "POST",
      headers: { ...authHeaders(true), "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ status, staff_note: replyText[aptId] || "" }),
    });
    if (r.ok) {
      setFlash(`✅ Appointment ${aptId} → ${status}`);
      void loadAll();
    }
  };

  return (
    <div className="mt-6 space-y-5 border-t border-slate-200 pt-5">
      {flash && <div role={replyFailed ? "alert" : "status"} className={`rounded-xl px-3 py-2 text-xs font-bold ${replyFailed ? "border border-rose-200 bg-rose-50 text-rose-900" : "bg-emerald-900 text-white"}`}>{flash}</div>}

      {/* Phase 2: Transactional Identity SQL Parity Card (Owner only) */}
      {parity && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="font-extrabold text-[#7A0C2E]"><StatusText text="🗄️" /> Phase 2 SQL Identity Parity:</span>{" "}
            <span>JSON={parity.json_count} • SQL={parity.sql_count} • Active Sessions={parity.active_sessions}</span>{" "}
            <span className={`font-bold ${parity.parity_ok ? "text-emerald-700" : "text-amber-700"}`}>
              ({parity.parity_ok ? "PARITY OK" : `${parity.missing_in_sql_count} unsynced`})
            </span>
          </div>
          <button
            type="button"
            onClick={() => void syncIdentitySql()}
            className="rounded-lg border border-[#7A0C2E] px-2.5 py-1 font-bold text-[#7A0C2E] bg-white"
          >
            ↻ Re-sync SQL Shadow Store
          </button>
        </div>
      )}

      {parityUnavailable && (
        <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <p>{te ? "SQL parity వివరాలు అందుబాటులో లేవు. Sync స్టేటస్ కన్ఫర్మ్ అవ్వలేదు." : "SQL parity details are unavailable. Sync status is not confirmed."}</p>
          <button type="button" onClick={() => void loadAll()} className="mt-2 rounded-lg border border-amber-800 bg-white px-3 py-2 font-bold">
            {te ? "Parity మళ్లీ చూడండి" : "Retry parity check"}
          </button>
        </div>
      )}

      {/* 1. Multi-Badge Verification Queue */}
      <div>
        <h3 className="text-xs font-extrabold uppercase tracking-wide text-[#7A0C2E]">
          <StatusText text="🪪" /> {te ? "బ్యాడ్జ్ వెరిఫికేషన్ క్యూ" : "Multi-Badge Verification Queue"} ({verifs.length})
        </h3>
        {verifs.length === 0 ? (
          <p className="mt-1 text-xs text-gray-400">{te ? "పెండింగ్ వెరిఫికేషన్‌లు లేవు" : "No pending badge verifications"}</p>
        ) : (
          <div className="mt-2 space-y-2">
            {verifs.map((v) => (
              <div key={v.id} className="rounded-xl border p-3 text-xs space-y-1.5">
                <div className="flex justify-between font-bold">
                  <span>{v.tsap_id} • {v.badge_type}</span>
                  <span className="text-gray-400">{String(v.submitted_at || "").slice(0, 16)}</span>
                </div>
                {v.summary && <div className="text-gray-700">{v.summary}</div>}
                <div className="flex flex-wrap gap-1.5">
                  <input
                    value={replyText[v.id] || ""}
                    onChange={(e) => setReplyText({ ...replyText, [v.id]: e.target.value })}
                    placeholder={te ? "Reviewer గమనిక…" : "Reviewer note…"}
                    aria-label="Verification review note"
                    className="flex-1 rounded-lg border px-2 py-1 text-xs"
                  />
                  <button type="button" onClick={() => void reviewBadge(v.id, "approved")} disabled={reviewBusy} className="rounded-lg bg-emerald-700 px-3 py-1 font-bold text-white">
                    <StatusText text="✓" /> Approve Badge
                  </button>
                  <button type="button" onClick={() => void reviewBadge(v.id, "rejected")} disabled={reviewBusy} className="rounded-lg bg-rose-100 px-3 py-1 font-bold text-rose-800">
                    ✕ Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 2. Moderation Appeals Queue */}
      <div>
        <h3 className="text-xs font-extrabold uppercase tracking-wide text-[#7A0C2E]">
          <StatusText text="⚖️" /> {te ? "మోడరేషన్ అప్పీల్స్ క్యూ" : "Moderation Appeals Queue"} ({appeals.length})
        </h3>
        {sla ? (
          <p data-testid="appeal-sla" className="mt-1 text-[11px] font-bold text-slate-600">
            {te ? sla.message_telugu : sla.message_en}
          </p>
        ) : null}
        {appeals.length === 0 ? (
          <p className="mt-1 text-xs text-gray-400">{te ? "పెండింగ్ అప్పీల్స్ లేవు" : "No pending moderation appeals"}</p>
        ) : (
          <div className="mt-2 space-y-2">
            {appeals.map((a) => (
              <div key={a.id} data-testid="appeal-card" className="rounded-xl border p-3 text-xs space-y-1.5">
                <div className="font-bold">{a.id} • Profile: {a.tsap_id}</div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <span
                    data-testid="appeal-wait"
                    className={`rounded-full px-2 py-0.5 font-bold ${a.wait?.overdue ? "bg-red-100 text-red-700" : "bg-amber-100 text-amber-900"}`}
                  >
                    ⏱ {te ? (a.wait?.text_te || "వేచి ఉన్న సమయం తెలియదు") : (a.wait?.text_en || "waiting time unknown")}
                  </span>
                  <span className="text-gray-500">
                    {te ? `గడువు: ${sla?.appeal_decision_days ?? 7} రోజులు` : `window: ${sla?.appeal_decision_days ?? 7} days`}
                  </span>
                  {a.wait?.overdue ? (
                    <span className="rounded-full bg-red-600 px-2 py-0.5 font-bold text-white">
                      {te ? "గడువు దాటింది" : "past the window"}
                    </span>
                  ) : null}
                </div>
                <div className="text-gray-700">{a.reason} {a.context_note ? `— ${a.context_note}` : ""}</div>
                {/* Phone first: the note gets the full width, the buttons sit below it.
                    Side by side only from sm upward, where there is room to type. */}
                <div className="flex flex-col gap-1.5 sm:flex-row sm:flex-wrap sm:items-center">
                  {/* Staff-console control labels stay English in both languages, the
                      same way the rest of this console does: the specs and screen
                      readers address them by those names, and renaming them per
                      language broke every Telugu case. Only the surrounding
                      sentence is translated. */}
                  <input
                    value={replyText[a.id] || ""}
                    onChange={(e) => setReplyText({ ...replyText, [a.id]: e.target.value })}
                    placeholder={te ? "Resolution గమనిక…" : "Resolution note…"}
                    aria-label="Appeal resolution note"
                    className="w-full min-h-11 rounded-lg border px-2 py-2 text-sm sm:flex-1 sm:min-w-[12rem]"
                  />
                  <div className="flex gap-1.5">
                    <button type="button" disabled={appealBusy} onClick={() => void resolveAppeal(a.id, "reinstated")} className="min-h-11 flex-1 whitespace-nowrap rounded-lg bg-emerald-700 px-3 py-1 font-bold text-white sm:flex-none">
                      Restore Profile
                    </button>
                    <button type="button" disabled={appealBusy} onClick={() => void resolveAppeal(a.id, "upheld")} className="min-h-11 flex-1 whitespace-nowrap rounded-lg bg-gray-200 px-3 py-1 font-bold text-gray-800 sm:flex-none">
                      Deny Appeal
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 2b. Monthly moderation summary - counted from stored rows */}
      <div>
        <h3 className="text-xs font-extrabold uppercase tracking-wide text-[#7A0C2E]">
          <StatusText text="📊" /> {te ? "నెలవారీ మోడరేషన్ సారాంశం" : "Monthly moderation summary"}
          {summary?.month ? ` (${summary.month})` : ""}
        </h3>
        {!summary ? (
          <p role="status" className="mt-1 text-xs text-gray-500">{te ? "లోడ్ అవుతోంది…" : "Loading…"}</p>
        ) : summary.unavailable ? (
          <p role="alert" className="mt-1 text-xs font-bold text-amber-900">
            {te ? "సారాంశం లోడ్ కాలేదు. ఇది సున్నా కాదు." : "Summary could not be loaded. This is not a zero."}
          </p>
        ) : (
          <div data-testid="moderation-summary" className="mt-2 grid gap-2 sm:grid-cols-2">
            <div className="rounded-xl border bg-white p-3 text-xs">
              <div className="font-bold text-[#7A0C2E]">{te ? "ఫిర్యాదులు" : "Reports"}</div>
              <ul className="mt-1 space-y-0.5 text-gray-700">
                <li>{te ? "అందినవి" : "received"}: <b>{summary.reports.received}</b></li>
                <li>{te ? "పరిష్కరించినవి" : "resolved"}: <b>{summary.reports.resolved}</b></li>
                <li>
                  {te ? "గడువులో" : "within the window"}: <b>{summary.reports.within_sla}</b>
                  {summary.reports.within_sla_percent === null ? "" : ` (${summary.reports.within_sla_percent}%)`}
                </li>
                <li>{te ? "మధ్యస్థ మొదటి స్పందన (గంటలు)" : "median first response (h)"}: <b>{summary.reports.median_first_response_hours ?? "—"}</b></li>
                <li>{te ? "ఇంకా తెరిచి ఉన్నవి" : "still open"}: <b>{summary.reports.open_backlog}</b>{summary.reports.open_overdue ? ` · ${te ? "గడువు దాటినవి" : "past window"}: ${summary.reports.open_overdue}` : ""}</li>
              </ul>
            </div>
            <div className="rounded-xl border bg-white p-3 text-xs">
              <div className="font-bold text-[#7A0C2E]">{te ? "అప్పీల్స్" : "Appeals"}</div>
              <ul className="mt-1 space-y-0.5 text-gray-700">
                <li>{te ? "అందినవి" : "received"}: <b>{summary.appeals.received}</b></li>
                <li>{te ? "నిర్ణయించినవి" : "decided"}: <b>{summary.appeals.decided}</b></li>
                <li>{te ? "సగటు నిర్ణయ సమయం (రోజులు)" : "average decision (days)"}: <b>{summary.appeals.average_wait_days ?? "—"}</b></li>
                <li>{te ? "ఇంకా తెరిచి ఉన్నవి" : "still open"}: <b>{summary.appeals.open_backlog}</b>{summary.appeals.open_overdue ? ` · ${te ? "గడువు దాటినవి" : "past window"}: ${summary.appeals.open_overdue}` : ""}</li>
              </ul>
            </div>
            <p className="sm:col-span-2 text-[10px] text-gray-500">
              {te ? "అన్ని సంఖ్యలు నిల్వ ఉన్న రికార్డుల నుంచి లెక్కించబడ్డాయి — ఎవరూ చేతితో టైప్ చేయలేదు."
                  : "Every figure is counted from stored records at request time. None of it is typed by hand."}
            </p>
          </div>
        )}
      </div>

      {/* 3. Support Tickets Queue */}
      <div>
        <h3 className="text-xs font-extrabold uppercase tracking-wide text-[#7A0C2E]">
          <StatusText text="🎫" /> {te ? "సపోర్ట్ టికెట్లు (సభ్యులు మరియు లాగిన్ లేని ఫిర్యాదులు)" : "Open Support Tickets (members and public complaints)"} ({ticketRead === "ready" ? tickets.length : "—"})
        </h3>
        {ticketRead === "loading" ? (
          <p role="status" className="mt-1 text-xs text-gray-500">{te ? "సపోర్ట్ టికెట్లు లోడ్ అవుతున్నాయి…" : "Loading support tickets…"}</p>
        ) : ticketRead === "error" ? (
          <div role="alert" className="mt-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
            <p>{te ? "సపోర్ట్ టికెట్లు లోడ్ కాలేదు. ఇది ఖాళీ క్యూ కాదు. మళ్లీ ప్రయత్నించండి." : "Support tickets could not be loaded. This is not an empty queue. Please retry."}</p>
            <button type="button" onClick={() => void loadTickets()} className="mt-2 min-h-11 rounded-lg border border-amber-500 px-3 font-bold">{te ? "టికెట్లు మళ్లీ లోడ్ చేయండి" : "Retry tickets"}</button>
          </div>
        ) : tickets.length === 0 ? (
          <p className="mt-1 text-xs text-gray-400">{te ? "ఓపెన్ సపోర్ట్ టికెట్లు లేవు" : "No open support tickets"}</p>
        ) : (
          <div className="mt-2 space-y-2">
            {tickets.map((t) => (
              <div key={t.ticket_id} className="rounded-xl border p-3 text-xs space-y-1.5">
                <div className="font-bold">{t.ticket_id} • {isPublicComplaint(t) ? (te ? "లాగిన్ లేని ఫిర్యాదు" : "Public complaint") : t.tsap_id} • [{t.category}] {t.subject}</div>
                {isPublicComplaint(t) && (
                  <div className="flex flex-wrap items-center gap-2 text-[11px]">
                    <span className="rounded-full bg-stone-100 px-2 py-0.5 font-bold text-stone-700">
                      {t.contact ? `${t.contact_kind === "phone" ? (te ? "ఫోన్" : "phone") : te ? "ఇమెయిల్" : "email"}: ${t.contact}` : te ? "reply మార్గం లేదు" : "no way to reply"}
                    </span>
                    {ticketAgeHours(t.created_at) !== null && (
                      <span className={ticketAckOverdue(t) ? "font-bold text-rose-700" : "text-stone-600"}>
                        {te ? "వయస్సు" : "age"}: {ticketAgeHours(t.created_at)}h
                        {ticketAckOverdue(t) ? (te ? " — 24 గంటల గడువు దాటింది" : " — past the 24-hour clock") : ""}
                      </span>
                    )}
                  </div>
                )}
                <div className="text-gray-700">{t.messages?.[0]?.text}</div>
                <div className="flex flex-wrap gap-1.5">
                  <input
                    value={replyText[t.ticket_id] || ""}
                    onChange={(e) => setReplyText({ ...replyText, [t.ticket_id]: e.target.value })}
                    placeholder={isPublicComplaint(t) ? (te ? "మీరు ఏం చేశారో రాయండి" : "Record what you did") : (te ? "సభ్యునికి reply…" : "Reply to member…")}
                    aria-label={isPublicComplaint(t) ? (te ? "సిబ్బంది గమనిక" : "Staff note") : "Support reply"}
                    className="flex-1 rounded-lg border px-2 py-1 text-xs"
                  />
                  <button type="button" onClick={() => void replyTicket(t.ticket_id)} className="min-h-11 rounded-lg bg-[#7A0C2E] px-3 py-1 font-bold text-white">
                    {isPublicComplaint(t) ? (te ? "గమనిక సేవ్ చెయ్యండి" : "Save internal note") : (te ? "సమాధానం పంపి క్లోజ్ చేయండి" : "Send & Close")}
                  </button>
                  {isPublicComplaint(t) && t.contact_kind === "phone" && (
                    <button type="button" onClick={() => void replyTicket(t.ticket_id, "record_call")} className="min-h-11 rounded-lg border px-3 py-1 font-bold">
                      {te ? "చేసిన కాల్ నమోదు చెయ్యండి" : "Log a call made"}
                    </button>
                  )}
                  {isPublicComplaint(t) && (
                    <button type="button" onClick={() => void replyTicket(t.ticket_id, "close_reviewed")} className="min-h-11 rounded-lg border px-3 py-1 font-bold">
                      {te ? "చూసినట్టు నమోదు చేసి మూసెయ్యండి" : "Close as reviewed (no message)"}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 4. Phase 2 Assisted Matchmaker Appointments Queue */}
      <div>
        <h3 className="text-xs font-extrabold uppercase tracking-wide text-[#7A0C2E]">
          <StatusText text="📅" /> {te ? "మ్యాచ్ మేకర్ కన్సల్టేషన్ రిక్వెస్ట్‌లు" : "Assisted Matchmaker Appointments"} ({appointments.length})
        </h3>
        {appointments.length === 0 ? (
          <p className="mt-1 text-xs text-gray-400">{te ? "పెండింగ్ కన్సల్టేషన్లు లేవు" : "No pending appointment requests"}</p>
        ) : (
          <div className="mt-2 space-y-2">
            {appointments.map((ap) => (
              <div key={ap.appointment_id} className="rounded-xl border p-3 text-xs space-y-1.5">
                <div className="font-bold">{ap.appointment_id} • {ap.tsap_id} ({ap.member_name}) • {ap.preferred_date} [{ap.preferred_slot}]</div>
                {ap.family_notes && <div className="text-gray-700">{ap.family_notes}</div>}
                <div className="flex flex-wrap gap-1.5">
                  <input
                    value={replyText[ap.appointment_id] || ""}
                    onChange={(e) => setReplyText({ ...replyText, [ap.appointment_id]: e.target.value })}
                    placeholder={te ? "Coordinator గమనిక / call సమయం…" : "Coordinator note / call window…"}
                    aria-label="Appointment coordinator note"
                    className="flex-1 rounded-lg border px-2 py-1 text-xs"
                  />
                  <button type="button" onClick={() => void updateAppt(ap.appointment_id, "confirmed")} className="rounded-lg bg-emerald-700 px-3 py-1 font-bold text-white">
                    Confirm Slot
                  </button>
                  <button type="button" onClick={() => void updateAppt(ap.appointment_id, "completed")} className="rounded-lg bg-[#7A0C2E] px-3 py-1 font-bold text-white">
                    Mark Completed
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Phases 3–12 Enterprise Governance Console */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-black text-[#7A0C2E]">
              {te ? "Phases 3–12 ఎంటర్‌ప్రైజ్ గవర్నెన్స్ & DR కన్సోల్" : "Phases 3–12 Enterprise Governance, Legal Holds & DR Console"}
            </h3>
            <p className="text-xs text-slate-600">
              Media Quarantine: <b>{quarantine.length}</b> • Open Refunds: <b>{refunds.length}</b> • Active Legal Holds: <b>{holds.length}</b>
            </p>
          </div>
          <button
            type="button"
            onClick={async () => {
              const r = await fetch("/api/admin/dr/drill", {
                method: "POST",
                headers: authHeaders(true),
                credentials: "same-origin",
              });
              const d = await readApiJson(r);
              if (r.ok && d.drill) {
                setDrDrill(d.drill);
                setFlash(`✅ Non-destructive DR Drill passed (${d.drill.drill_id})`);
              }
            }}
            className="rounded-xl bg-emerald-700 px-3.5 py-1.5 text-xs font-bold text-white"
          >
            Run Non-Destructive DR Drill
          </button>
        </div>

        {drDrill && (
          <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs">
            <b>{drDrill.drill_id}</b> • SHA-256: <code>{drDrill.snapshot_sha256?.slice(0, 24)}…</code> • SQL Parity:{" "}
            <b>{drDrill.sql_parity_ok ? "Verified" : "Mismatch"}</b> ({drDrill.duration_ms} ms)
          </div>
        )}

        {/* Phase 5 Refunds Queue. Telugu headings are drafts: NEEDS_TELUGU_REVIEW */}
        {refunds.length > 0 && (
          <div className="space-y-2">
            <div className="text-xs font-bold text-slate-700">{te ? "తెరిచి ఉన్న Billing / Refund కేసులు" : "Open Billing / Refund Cases"}</div>
            {refunds.map((rf) => (
              <div key={rf.refund_id} className="rounded-xl border border-slate-200 p-2.5 text-xs flex flex-wrap items-center justify-between gap-2">
                <span>
                  <b>{rf.refund_id}</b> • {rf.tsap_id} • ₹{rf.amount_inr} — {rf.reason}
                </span>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={async () => {
                      const r = await fetch(`/api/admin/refunds/${rf.refund_id}/resolve`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json", ...authHeaders(true) },
                        credentials: "same-origin",
                        body: JSON.stringify({ status: "approved", staff_note: "Verified ledger entry; approved." }),
                      });
                      if (r.ok) {
                        setFlash(`✅ Refund ${rf.refund_id} approved`);
                        await loadAll();
                      }
                    }}
                    className="rounded-lg bg-emerald-700 px-2.5 py-1 font-bold text-white"
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      const r = await fetch(`/api/admin/refunds/${rf.refund_id}/resolve`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json", ...authHeaders(true) },
                        credentials: "same-origin",
                        body: JSON.stringify({ status: "rejected", staff_note: "No matching duplicate charge." }),
                      });
                      if (r.ok) {
                        setFlash(`Refund ${rf.refund_id} closed`);
                        await loadAll();
                      }
                    }}
                    className="rounded-lg bg-rose-700 px-2.5 py-1 font-bold text-white"
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Phase 7 Legal Holds */}
        <div className="rounded-xl border border-slate-200 p-3 space-y-2">
          <div className="text-xs font-bold text-slate-800">{te ? "Phase 7 — Dispute Legal Holds (Destructive Purge ఆగుతుంది)" : "Phase 7 — Dispute Legal Holds (Blocks Destructive Purge)"}</div>
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              value={holdTargetId}
              onChange={(e) => setHoldTargetId(e.target.value.toUpperCase())}
              placeholder="TSAP ID"
              aria-label="Legal hold TSAP ID"
              className="rounded-lg border px-2.5 py-1.5 text-xs font-mono"
            />
            <input
              value={holdReason}
              onChange={(e) => setHoldReason(e.target.value)}
              placeholder={te ? "Dispute / investigation కారణం (మినిమమ్ 8 అక్షరాలు)" : "Dispute / investigation reason (min 8 chars)"}
              aria-label="Legal hold reason"
              className="rounded-lg border px-2.5 py-1.5 text-xs flex-1"
            />
            <button
              type="button"
              onClick={async () => {
                const r = await fetch("/api/admin/legal-holds", {
                  method: "POST",
                  headers: { "Content-Type": "application/json", ...authHeaders(true) },
                  credentials: "same-origin",
                  body: JSON.stringify({ tsap_id: holdTargetId, reason: holdReason }),
                });
                if (r.ok) {
                  setHoldTargetId("");
                  setHoldReason("");
                  setFlash("✅ Legal hold placed");
                  await loadAll();
                }
              }}
              className="rounded-lg bg-[#7A0C2E] px-3 py-1.5 text-xs font-bold text-white"
            >
              Place Hold
            </button>
          </div>
          {holds.map((h) => (
            <div key={h.hold_id} className="flex items-center justify-between rounded-lg bg-amber-50 px-3 py-1.5 text-xs">
              <span><b>{h.hold_id}</b> • {h.tsap_id} — {h.reason}</span>
              <button
                type="button"
                onClick={async () => {
                  const r = await fetch(`/api/admin/legal-holds/${h.hold_id}/release`, {
                    method: "POST",
                    headers: authHeaders(true),
                    credentials: "same-origin",
                  });
                  if (r.ok) await loadAll();
                }}
                className="font-bold text-[#7A0C2E] underline"
              >
                Release
              </button>
            </div>
          ))}
        </div>

        {/* Phase 8 Feature Flags */}
        <div className="rounded-xl border border-slate-200 p-3 space-y-2">
          <div className="text-xs font-bold text-slate-800">{te ? "Phase 8 — Governed Feature Flags (డిఫాల్ట్‌గా మూసివేత)" : "Phase 8 — Governed Feature Flags (Default-Closed)"}</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {Object.entries(flags).map(([k, v]: [string, any]) => (
              <div key={k} className="flex items-center justify-between rounded-lg border px-3 py-1.5 text-xs">
                <span className="font-mono">{k}</span>
                <button
                  type="button"
                  onClick={async () => {
                    const r = await fetch("/api/admin/flags", {
                      method: "POST",
                      headers: { "Content-Type": "application/json", ...authHeaders(true) },
                      credentials: "same-origin",
                      body: JSON.stringify({ flag: k, enabled: !v?.enabled, owner: v?.owner || "platform-ops" }),
                    });
                    if (r.ok) await loadAll();
                  }}
                  className={`rounded-full px-2.5 py-0.5 font-bold ${
                    v?.enabled ? "bg-emerald-100 text-emerald-900" : "bg-slate-200 text-slate-700"
                  }`}
                >
                  {v?.enabled ? "ON" : "OFF"}
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Phase 9 Advisory-Only Assist + Kill Switch */}
        <div className="rounded-xl border border-slate-200 p-3 space-y-2" role="region" aria-label={te ? "రివ్యూ సహాయకం" : "Advisory moderation assist"}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold text-slate-800">
              {te ? "పర్సనల్ వివరాలు తొలగించిన రివ్యూ సహాయకం - తుది డిసిషన్ మనుషులదే" : "Phase 9 - PII-Redacted Assist Triage (Human Authority Only)"}
            </span>
            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={() => void setAssistEnabled(true)}
                className="rounded-lg bg-emerald-700 px-2.5 py-1 text-[11px] font-bold text-white"
              >
                {te ? "సహాయకం స్టార్ట్ చేయండి" : "Enable Assist"}
              </button>
              <button
                type="button"
                onClick={() => void setAssistEnabled(false)}
                className="rounded-lg bg-rose-700 px-2.5 py-1 text-[11px] font-bold text-white"
              >
                {te ? "సహాయకం ఆపేయండి" : "Disable Assist"}
              </button>
            </div>
          </div>
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              value={aiInput}
              onChange={(e) => setAiInput(e.target.value)}
              placeholder={te ? "రివ్యూ లేదా సహాయ గమనిక ఇవ్వండి (ఫోన్, ఈమెయిల్ వివరాలు తొలగిస్తాం)" : "Paste moderation or support note (phones/emails auto-redacted)…"}
              aria-label={te ? "రివ్యూ గమనిక" : "Advisory triage input text"}
              className="rounded-lg border px-2.5 py-1.5 text-xs flex-1"
            />
            <button
              type="button"
              onClick={async () => {
                const r = await fetch("/api/admin/ai-assist/triage", {
                  method: "POST",
                  headers: { "Content-Type": "application/json", ...authHeaders(true) },
                  credentials: "same-origin",
                  body: JSON.stringify({ kind: "moderation", text: aiInput, distinct_reporters: 1 }),
                });
                const d = await readApiJson(r);
                if (r.ok) setAiResult(d.triage);
                else setFlash(d?.detail || "Assist is disabled by kill-switch.");
              }}
              className="rounded-lg bg-[#7A0C2E] px-3 py-1.5 text-xs font-bold text-white"
            >
              {te ? "పర్సనల్ వివరాలు తొలగించి రివ్యూ చేయండి" : "Run Redacted Triage"}
            </button>
          </div>
          {aiResult && (
            <div className="rounded-lg bg-slate-50 p-2.5 text-xs space-y-1">
              <div>
                <b>{te ? "ప్రాధాన్యత:" : "Priority:"}</b> {aiResult.priority} • <b>{te ? "నిర్ణయ ఎక్కువారం:" : "Authority:"}</b> {aiResult.authority} •{" "}
                <b>{te ? "రివ్యూ పాలసీ:" : "SOP:"}</b> {aiResult.recommended_human_sop}
              </div>
              <div className="text-slate-600">
                <b>{te ? "పర్సనల్ వివరాలు తొలగించిన ముందస్తు దృశ్యం:" : "Redacted Preview:"}</b> {aiResult.redacted_summary}
              </div>
            </div>
          )}
        </div>

        {/* Phase 3 Verified Community Event & Org Portal Publisher */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div className="rounded-xl border border-slate-200 p-3 space-y-2">
            <div className="text-xs font-bold text-slate-800">{te ? "వెరిఫై చేసిన పరిచయ ప్లాట్‌ఫారమ్ Event పబ్లిష్ చేయండి" : "Publish Verified Parichaya Vedika Event"}</div>
            <input value={evTitle} onChange={(e) => setEvTitle(e.target.value)} placeholder={te ? "Event టైటిల్" : "Event title"} aria-label={te ? "Event టైటిల్" : "Event title"} className="w-full rounded-lg border px-2.5 py-1.5 text-xs" />
            <div className="grid grid-cols-2 gap-2">
              <input value={evCity} onChange={(e) => setEvCity(e.target.value)} placeholder={te ? "నగరం" : "City"} aria-label={te ? "Event నగరం" : "Event city"} className="rounded-lg border px-2.5 py-1.5 text-xs" />
              <input type="date" value={evDate} onChange={(e) => setEvDate(e.target.value)} aria-label={te ? "Event తేదీ" : "Event date"} className="rounded-lg border px-2.5 py-1.5 text-xs" />
            </div>
            <input value={evOrg} onChange={(e) => setEvOrg(e.target.value)} placeholder={te ? "వెరిఫై చేసిన నిర్వాహకుడు" : "Verified organizer"} aria-label="Event organizer" className="w-full rounded-lg border px-2.5 py-1.5 text-xs" />
            <button
              type="button"
              onClick={async () => {
                const r = await fetch("/api/admin/events", {
                  method: "POST",
                  headers: { "Content-Type": "application/json", ...authHeaders(true) },
                  credentials: "same-origin",
                  body: JSON.stringify({ title_en: evTitle, city: evCity, event_date: evDate, organizer: evOrg }),
                });
                if (r.ok) {
                  setEvTitle("");
                  setEvOrg("");
                  setFlash("✅ Verified community event published");
                }
              }}
              className="rounded-lg bg-[#7A0C2E] px-3 py-1.5 text-xs font-bold text-white"
            >
              Publish Event
            </button>
          </div>

          <div className="rounded-xl border border-slate-200 p-3 space-y-2">
            <div className="text-xs font-bold text-slate-800">{te ? "White-Label Organization Portal క్రియేట్ చేయండి" : "Create White-Label Organization Portal"}</div>
            <div className="grid grid-cols-2 gap-2">
              <input value={orgSlug} onChange={(e) => setOrgSlug(e.target.value.toLowerCase())} placeholder={te ? "slug (ఉదా. hyd-seva)" : "slug (e.g. hyd-seva)"} aria-label="Organization slug" className="rounded-lg border px-2.5 py-1.5 text-xs font-mono" />
              <input value={orgCaste} onChange={(e) => setOrgCaste(e.target.value)} placeholder={te ? "కులం ఫిల్టర్" : "Community filter"} aria-label={te ? "Organization కులం ఫిల్టర్" : "Organization community filter"} className="rounded-lg border px-2.5 py-1.5 text-xs" />
            </div>
            <input value={orgName} onChange={(e) => setOrgName(e.target.value)} placeholder={te ? "వెరిఫై చేసిన సంస్థ పేరు" : "Verified Organization Name"} aria-label={te ? "Organization పేరు" : "Organization name"} className="w-full rounded-lg border px-2.5 py-1.5 text-xs" />
            <button
              type="button"
              onClick={async () => {
                const r = await fetch("/api/admin/orgs", {
                  method: "POST",
                  headers: { "Content-Type": "application/json", ...authHeaders(true) },
                  credentials: "same-origin",
                  body: JSON.stringify({ slug: orgSlug, org_name_en: orgName, community_filter: orgCaste }),
                });
                if (r.ok) {
                  setOrgSlug("");
                  setOrgName("");
                  setFlash("✅ White-label organization portal published");
                }
              }}
              className="rounded-lg bg-[#7A0C2E] px-3 py-1.5 text-xs font-bold text-white"
            >
              Publish Org Portal
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
