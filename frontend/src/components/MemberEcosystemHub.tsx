"use client";

import { CreditCard, Download, LockKeyhole, Printer, Ticket, Users } from "lucide-react";

import { useCallback, useEffect, useRef, useState } from "react";
import { authHeaders, readApiJson } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { chatTicketsFrom, supportTicketsFrom, type ChatTicket } from "@/lib/support-tickets";
import { bucketKindLabel, planDisplayName } from "@/lib/plan-names";
import ListStatusAnnouncer from "@/components/ListStatusAnnouncer";

export type EcosystemSection = "family" | "ledger" | "privacy" | "support";

export default function MemberEcosystemHub({
  myId,
  section,
}: {
  myId: string;
  section: EcosystemSection;
}) {
  const { lang } = useLang();
  const te = lang === "te";
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState("");
  const [toastError, setToastError] = useState(false);

  // Credit ledger & receipts
  const [ledger, setLedger] = useState<any>(null);
  const [receipts, setReceipts] = useState<any[]>([]);

  const financeReadEpoch = useRef(0);
  const [ledgerRead, setLedgerRead] = useState<"loading" | "ready" | "error">("loading");
  const [receiptRead, setReceiptRead] = useState<"loading" | "ready" | "error">("loading");

  // Family collaboration
  const [family, setFamily] = useState<any>(null);
  const [collabName, setCollabName] = useState("");
  const [collabRelation, setCollabRelation] = useState("father");
  const [suggestId, setSuggestId] = useState("");
  const [suggestNote, setSuggestNote] = useState("");

  // Private photo access grants
  const [photoAccess, setPhotoAccess] = useState<any>({ incoming: [], outgoing: [] });

  const photoReadEpoch = useRef(0);
  const [photoRead, setPhotoRead] = useState<"loading" | "ready" | "error">("loading");

  // Support tickets
  const [tickets, setTickets] = useState<any[]>([]);
  const ticketReadEpoch = useRef(0);
  const [ticketRead, setTicketRead] = useState<"loading" | "ready" | "error">("loading");
  // Help-chat tickets: the member's own question and the team's answer to it. Separate from the
  // desk tickets above because they are a different record, but shown here so the member has one
  // place to look for "did anyone answer me".
  const [chatTickets, setChatTickets] = useState<ChatTicket[]>([]);
  const [chatRead, setChatRead] = useState<"loading" | "ready" | "error">("loading");
  const [tktCategory, setTktCategory] = useState("general");
  const [tktSubject, setTktSubject] = useState("");
  const [tktMessage, setTktMessage] = useState("");

  const loadSection = useCallback(async () => {
    if (!myId) return;
    setToast("");
    try {
      if (section === "ledger") {
        const epoch = ++financeReadEpoch.current;
        setLedgerRead("loading"); setReceiptRead("loading");
        const count = (n: unknown) => typeof n === "number" && Number.isSafeInteger(n) && n >= 0;
        const text = (t: unknown) => typeof t === "string";
        await Promise.all([
          (async () => { try {
            const r = await fetch(`/api/credits/${encodeURIComponent(myId)}/ledger`, { headers: authHeaders(), credentials: "same-origin" });
            const d = await readApiJson(r);
            if (epoch !== financeReadEpoch.current) return;
            if (!r.ok || !d || d.tsap_id !== myId || !count(d.available_credits) || !Array.isArray(d.buckets) ||
                !d.buckets.every((b: any) => b && text(b.bucket_id) && text(b.plan_code) && text(b.kind) && count(b.remaining) && count(b.granted) && text(b.status) && (b.expires_at == null || text(b.expires_at))) ||
                (d.policy_en !== undefined && !text(d.policy_en)) || (d.policy_te !== undefined && !text(d.policy_te))) throw new Error("Invalid credits read");
            setLedger(d); setLedgerRead("ready");
          } catch { if (epoch === financeReadEpoch.current) setLedgerRead("error"); } })(),
          (async () => { try {
            const r = await fetch(`/api/payments/${encodeURIComponent(myId)}/receipts`, { headers: authHeaders(), credentials: "same-origin" });
            const d = await readApiJson(r);
            if (epoch !== financeReadEpoch.current) return;
            if (!r.ok || !d || d.tsap_id !== myId || !Array.isArray(d.receipts) ||
                !d.receipts.every((rc: any) => rc && rc.tsap_id === myId && text(rc.receipt_no) && count(rc.amount_inr) && text(rc.plan) && text(rc.payment_ref) && text(rc.paid_at))) throw new Error("Invalid receipts read");
            setReceipts(d.receipts); setReceiptRead("ready");
          } catch { if (epoch === financeReadEpoch.current) setReceiptRead("error"); } })(),
        ]);
      } else if (section === "family") {
        const fr = await fetch(`/api/family/${encodeURIComponent(myId)}`, { headers: authHeaders(), credentials: "same-origin" });
        if (fr.ok) setFamily(await readApiJson(fr));
      } else if (section === "privacy") {
        const epoch = ++photoReadEpoch.current;
        setPhotoRead("loading");
        try {
          const pr = await fetch(`/api/photo/access/${encodeURIComponent(myId)}`, { headers: authHeaders(), credentials: "same-origin" });
          const data = await readApiJson(pr);
          if (epoch !== photoReadEpoch.current) return;
          const rows = (value: unknown) => Array.isArray(value) && value.every(g => g && typeof g === "object" &&
            typeof g.id === "string" && !!g.id.trim() && typeof g.viewer_id === "string" && !!g.viewer_id.trim() && typeof g.owner_id === "string" && !!g.owner_id.trim() &&
            ["pending", "approved", "declined", "revoked", "expired"].includes(g.status) &&
            (g.note === undefined || typeof g.note === "string"));
          if (!pr.ok || !data || (data.tsap_id !== undefined && data.tsap_id !== myId) || !rows(data.incoming) || !rows(data.outgoing) ||
              !data.incoming.every((g: any) => g.owner_id === myId) || !data.outgoing.every((g: any) => g.viewer_id === myId)) {
            throw new Error("Photo permissions unavailable");
          }
          setPhotoAccess(data); setPhotoRead("ready");
        } catch {
          if (epoch === photoReadEpoch.current) setPhotoRead("error");
        }
      } else if (section === "support") {
        const epoch = ++ticketReadEpoch.current;
        setTicketRead("loading");
        setTickets([]);
        setChatRead("loading");
        setChatTickets([]);
        const readChat = (async () => {
          try {
            const cr = await fetch("/api/support-bot/my-tickets", { headers: authHeaders(), credentials: "same-origin", cache: "no-store" });
            const rows = cr.ok ? chatTicketsFrom(await readApiJson(cr)) : null;
            if (epoch !== ticketReadEpoch.current) return;
            if (rows === null) throw new Error("Help chat tickets unavailable");
            setChatTickets(rows);
            setChatRead("ready");
          } catch {
            if (epoch !== ticketReadEpoch.current) return;
            setChatTickets([]);
            setChatRead("error");
          }
        })();
        try {
          const sr = await fetch(`/api/support/tickets/${encodeURIComponent(myId)}`, { headers: authHeaders(), credentials: "same-origin" });
          const rows = sr.ok ? supportTicketsFrom(await readApiJson(sr)) : null;
          if (epoch !== ticketReadEpoch.current) return;
          if (rows === null) throw new Error("Support tickets unavailable");
          setTickets(rows);
          setTicketRead("ready");
        } catch {
          if (epoch !== ticketReadEpoch.current) return;
          setTickets([]);
          setTicketRead("error");
        }
        await readChat;
      }
    } catch {
      /* ignore */
    }
  }, [myId, section]);

  useEffect(() => {
    void loadSection();
    return () => { ticketReadEpoch.current++; photoReadEpoch.current++; financeReadEpoch.current++; };
  }, [loadSection]);

  const inviteFamily = async () => {
    if (!collabName.trim()) return;
    setBusy(true);
    try {
      const r = await fetch(`/api/family/${encodeURIComponent(myId)}/invite`, {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({ name: collabName, relation: collabRelation, can_shortlist: true, can_suggest: true }),
      });
      const d = await readApiJson(r);
      if (r.ok && d.success) {
        setCollabName("");
        setToast(
          te
            ? `ఆహ్వాన కోడ్ సిద్ధం: ${d.invite?.invite_code}`
            : `Family invite code created: ${d.invite?.invite_code}`,
        );
        await loadSection();
      } else {
        setToast(d.detail || "Could not create invite.");
      }
    } finally {
      setBusy(false);
    }
  };

  const revokeFamily = async (collabId: string) => {
    setBusy(true);
    try {
      const r = await fetch(`/api/family/${encodeURIComponent(myId)}/revoke/${encodeURIComponent(collabId)}`, {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
      });
      if (r.ok) {
        setToast(te ? "కుటుంబ యాక్సెస్ రద్దు చేయబడింది." : "Collaborator access revoked.");
        await loadSection();
      }
    } finally {
      setBusy(false);
    }
  };

  const saveFamilySuggestion = async () => {
    if (!suggestId.trim()) return;
    setBusy(true);
    try {
      const r = await fetch(`/api/family/${encodeURIComponent(myId)}/suggest`, {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({ candidate_tsap_id: suggestId.trim().toUpperCase(), note: suggestNote }),
      });
      const d = await readApiJson(r);
      if (r.ok && d.success) {
        setSuggestId("");
        setSuggestNote("");
        setToast(te ? "సంబంధం సూచన నమోదైంది." : "Match suggestion recorded.");
        await loadSection();
      } else {
        setToast(d.detail || "Could not record suggestion.");
      }
    } finally {
      setBusy(false);
    }
  };

  const respondPhotoGrant = async (grantId: string, decision: "approved" | "declined" | "revoked") => {
    if (photoRead !== "ready") return;
    setBusy(true);
    try {
      const r = await fetch("/api/photo/access/respond", {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({ owner_id: myId, grant_id: grantId, decision, days: 7 }),
      });
      if (r.ok) {
        setToast(te ? `ఫోటో అనుమతి స్టేటస్: ${decision}` : `Photo access updated: ${decision}`);
        await loadSection();
      }
    } finally {
      setBusy(false);
    }
  };

  const downloadDataExport = async () => {
    setBusy(true);
    setToastError(false);
    setToast("");
    try {
      const r = await fetch(`/api/me/${encodeURIComponent(myId)}/data-export`, {
        headers: authHeaders(),
        credentials: "same-origin",
      });
      if (!r.ok) {
        setToastError(true);
        setToast(te ? "డేటా డౌన్‌లోడ్ సాధ్యం కాలేదు." : "Could not export account data.");
        return;
      }
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `mana-vivaha-data-${myId}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setToast(te ? "మీ ఖాతా డేటా JSON డౌన్‌లోడ్ అయింది." : "Your account data export (JSON) has downloaded.");
    } catch {
      setToastError(true);
      setToast(te ? "డేటా డౌన్‌లోడ్ సాధ్యం కాలేదు. మళ్లీ ప్రయత్నించండి." : "Could not export account data. Please retry.");
    } finally {
      setBusy(false);
    }
  };

  const submitTicket = async () => {
    if (ticketRead !== "ready") return;
    if (tktSubject.trim().length < 4 || tktMessage.trim().length < 10) {
      setToast(te ? "విషయం మరియు పూర్తి వివరాలు రాయండి." : "Please enter both a subject and detailed message.");
      return;
    }
    setBusy(true);
    setToast("");
    setToastError(false);
    try {
      const r = await fetch("/api/support/tickets", {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({ tsap_id: myId, category: tktCategory, subject: tktSubject, message: tktMessage }),
      });
      const d = await readApiJson(r);
      if (r.ok && d.success) {
        setTktSubject("");
        setTktMessage("");
        setToast(te ? `టికెట్ నమోదైంది: ${d.ticket?.ticket_id}` : `Support ticket created: ${d.ticket?.ticket_id}`);
        await loadSection();
      } else {
        setToastError(true);
        setToast(te ? "టికెట్ సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Ticket was not saved. Please retry.");
      }
    } catch {
      setToastError(true);
      setToast(te ? "టికెట్ సేవ్ అయ్యిందో కన్ఫర్మ్ చేయలేకపోయాం. మళ్లీ పంపే ముందు టికెట్లను రీలోడ్ చేయండి." : "Could not confirm the ticket was saved. Reload your tickets before submitting again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      {toast && (
        <div
          role={toastError ? "alert" : "status"}
          className={`rounded-2xl border px-4 py-2.5 text-xs font-bold ${toastError ? "border-rose-200 bg-rose-50 text-rose-900" : "border-emerald-200 bg-emerald-50 text-emerald-900"}`}
        >
          {toast}
        </div>
      )}

      {section === "ledger" && (
        <section className="mv-surface mv-surface__body space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-extrabold text-[#7A0C2E]">
                <CreditCard aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /> {te ? "క్రెడిట్ లెడ్జర్ & చెల్లింపు రసీదులు" : "FIFO Credit Ledger & Payment Receipts"}
              </h2>
              <p className="text-xs text-slate-600 mt-0.5">
                {te ? ledger?.policy_te || "ప్లాన్ గడువు ప్రకారం క్రెడిట్లు FIFO క్రమంలో వాడబడతాయి." : ledger?.policy_en || "Paid plan credits follow 30/45/60/90-day FIFO validity; registration free credits never expire."}
              </p>
            </div>
            <div className="rounded-2xl bg-rose-50 border border-rose-200 px-4 py-2 text-center">
              <div className="text-xl font-black text-[#7A0C2E]">{ledgerRead === "ready" ? ledger?.available_credits : "—"}</div>
              <div className="text-[10px] font-bold text-slate-600">{te ? "అందుబాటులో ఉన్న క్రెడిట్లు" : "Available Credits"}</div>
            </div>
          </div>

          {ledgerRead !== "ready" ? <div className="space-y-2">
            <p role={ledgerRead === "error" ? "alert" : "status"} className="text-xs text-slate-700">{ledgerRead === "error" ? (te ? "క్రెడిట్ వివరాలు లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Credit history could not be loaded. Please retry.") : (te ? "క్రెడిట్ వివరాలు లోడ్ అవుతున్నాయి…" : "Loading credit history…")}</p>
            {ledgerRead === "error" && <button type="button" className="min-h-11 rounded-xl border border-maroon px-4 py-2 font-bold text-maroon" onClick={() => void loadSection()}>{te ? "క్రెడిట్ వివరాలు మళ్లీ లోడ్ చేయండి" : "Retry credit history"}</button>}
          </div> : <>
          <div className="space-y-2">
            <h3 className="text-xs font-extrabold uppercase tracking-wide text-slate-500">
              {te ? "యాక్టివ్ క్రెడిట్ బకెట్లు" : "Credit Buckets"}
            </h3>
            {(ledger?.buckets || []).length === 0 && (
              <p className="text-xs text-slate-500">{te ? "క్రెడిట్ బకెట్లు లేవు." : "No credit buckets recorded yet."}</p>
            )}
            <div className="grid gap-2 sm:grid-cols-2">
              {(ledger?.buckets || []).map((b: any) => (
                <div key={b.bucket_id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                  <div className="flex items-center justify-between font-bold text-slate-900">
                    <span>{planDisplayName(b.plan_code, te)} ({bucketKindLabel(b.kind, te)})</span>
                    <span className="text-[#7A0C2E]">{b.remaining}/{b.granted}</span>
                  </div>
                  <div className="mt-1 text-[11px] text-slate-500">
                    {b.expires_at
                      ? (te ? `గడువు: ${String(b.expires_at).slice(0, 10)}` : `Expires: ${String(b.expires_at).slice(0, 10)}`)
                      : (te ? "గడువు ముగియదు" : "Non-expiring")}
                    {" • "}{b.status}
                  </div>
                </div>
              ))}
            </div>
          </div>

          </>}
          {receiptRead !== "ready" ? <div className="space-y-2 border-t border-slate-100 pt-3">
            <p role={receiptRead === "error" ? "alert" : "status"} className="text-xs text-slate-700">{receiptRead === "error" ? (te ? "చెల్లింపు రసీదులు లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Payment receipts could not be loaded. Please retry.") : (te ? "చెల్లింపు రసీదులు లోడ్ అవుతున్నాయి…" : "Loading payment receipts…")}</p>
            {receiptRead === "error" && <button type="button" className="min-h-11 rounded-xl border border-maroon px-4 py-2 font-bold text-maroon" onClick={() => void loadSection()}>{te ? "రసీదులు మళ్లీ లోడ్ చేయండి" : "Retry payment receipts"}</button>}
          </div> :
          <div className="space-y-2 border-t border-slate-100 pt-3">
            <h3 className="text-xs font-extrabold uppercase tracking-wide text-slate-500">
              {te ? "చెల్లింపు రసీదులు" : "Verified Payment Receipts"}
            </h3>
            {receipts.length === 0 ? (
              <p className="text-xs text-slate-500">{te ? "ఇంకా చెల్లింపు రసీదులు లేవు." : "No paid orders recorded on this account yet."}</p>
            ) : (
              <div className="space-y-2">
                {receipts.map((rc) => (
                  <div key={rc.receipt_no} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-gold/30 bg-white p-3 text-xs">
                    <div>
                      <div className="font-mono font-bold text-[#7A0C2E]">{rc.receipt_no} • ₹{rc.amount_inr}</div>
                      <div className="text-[11px] text-slate-600">{rc.plan} • Ref: {rc.payment_ref} • {String(rc.paid_at).slice(0, 10)}</div>
                    </div>
                    <button
                      type="button"
                      onClick={() => window.print()}
                      className="rounded-xl border border-[#7A0C2E] px-3 py-1.5 font-bold text-[#7A0C2E] hover:bg-rose-50"
                    >
                      <Printer aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /> {te ? "ప్రింట్" : "Print"}
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
          }
        </section>
      )}

      {section === "family" && (
        <section className="mv-surface mv-surface__body space-y-4">
          <div>
            <h2 className="text-base font-extrabold text-[#7A0C2E]">
              <Users aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /> {te ? "కుటుంబ సహకార కేంద్రం (Family Collaboration)" : "Family Collaboration Hub"}
            </h2>
            <p className="text-xs text-slate-600 mt-1">
              {te
                ? "తల్లిదండ్రులు లేదా తోబుట్టువులు సంబంధాలను షార్ట్‌లిస్ట్ చేసి సూచించడానికి ఆహ్వానించండి. సంప్రదింపు అన్‌లాక్ మరియు ఖాతా తొలగింపు ఎప్పుడూ ప్రొఫైల్ యజమాని చేతిలోనే ఉంటాయి."
                : "Invite parents, siblings, or guardians to shortlist and suggest matches with transparent activity logs. Contact sharing and account deletion remain strictly owner-only."}
            </p>
          </div>

          <div className="grid gap-2 sm:grid-cols-3">
            <input
              value={collabName}
              onChange={(e) => setCollabName(e.target.value)}
              placeholder={te ? "కుటుంబ సభ్యుని పేరు" : "Family member name"}
              aria-label={te ? "కుటుంబ సభ్యుని పేరు" : "Family member name"}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <select
              value={collabRelation}
              onChange={(e) => setCollabRelation(e.target.value)}
              aria-label={te ? "బంధుత్వం" : "Relationship"}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs bg-white"
            >
              <option value="father">{te ? "తండ్రి (Father)" : "Father"}</option>
              <option value="mother">{te ? "తల్లి (Mother)" : "Mother"}</option>
              <option value="brother">{te ? "సోదరుడు (Brother)" : "Brother"}</option>
              <option value="sister">{te ? "సోదరి (Sister)" : "Sister"}</option>
              <option value="guardian">{te ? "సంరక్షకులు (Guardian)" : "Guardian"}</option>
            </select>
            <button
              type="button"
              disabled={busy || !collabName.trim()}
              onClick={() => void inviteFamily()}
              className="rounded-xl bg-[#7A0C2E] px-4 py-2 text-xs font-bold text-white disabled:opacity-50"
            >
              + {te ? "ఆహ్వాన కోడ్ సృష్టించు" : "Generate Invite Code"}
            </button>
          </div>

          {(family?.pending_invites || []).length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs space-y-1">
              <div className="font-bold text-amber-900">{te ? "పెండింగ్ ఆహ్వాన కోడ్‌లు:" : "Pending Invite Codes:"}</div>
              {family.pending_invites.map((inv: any) => (
                <div key={inv.invite_code} className="flex flex-wrap items-center justify-between gap-2">
                  <span>{inv.collaborator_name} ({inv.relation})</span>
                  <code className="rounded bg-white px-2 py-0.5 font-mono font-bold text-[#7A0C2E]">{inv.invite_code}</code>
                </div>
              ))}
            </div>
          )}

          {(family?.collaborators || []).length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-extrabold uppercase text-slate-500">{te ? "కుటుంబ సభ్యులు" : "Collaborators"}</h3>
              {family.collaborators.map((c: any) => (
                <div key={c.collaborator_id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-xs">
                  <div>
                    <span className="font-bold text-slate-900">{c.name}</span> ({c.relation}) • <span className="font-semibold">{c.status}</span>
                  </div>
                  {c.status === "active" && (
                    <button
                      type="button"
                      onClick={() => void revokeFamily(c.collaborator_id)}
                      className="text-rose-700 font-bold underline"
                    >
                      {te ? "రద్దు చేయి" : "Revoke"}
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="border-t border-slate-100 pt-3 space-y-2">
            <h3 className="text-xs font-extrabold uppercase text-slate-500">{te ? "కుటుంబ చర్చ కోసం ప్రొఫైల్ నోట్ దాచుకోండి" : "Save a Profile for Family Review"}</h3>
            <div className="flex flex-col sm:flex-row gap-2">
              <input
                value={suggestId}
                onChange={(e) => setSuggestId(e.target.value.toUpperCase())}
                placeholder="TSAP ID (e.g. RED001)"
                aria-label="Suggested Profile ID"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-mono sm:w-44"
              />
              <input
                value={suggestNote}
                onChange={(e) => setSuggestNote(e.target.value)}
                placeholder={te ? "కుటుంబ గమనిక (ఉదా: మంచి విద్యా నేపథ్యం)…" : "Family note (e.g. Good education & same district)…"}
                aria-label="Family note"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs flex-1"
              />
              <button
                type="button"
                disabled={busy || !suggestId.trim()}
                onClick={() => void saveFamilySuggestion()}
                className="rounded-xl border border-[#7A0C2E] px-4 py-2 text-xs font-bold text-[#7A0C2E] disabled:opacity-50"
              >
                {te ? "నోట్ దాచుకోండి" : "Save Note"}
              </button>
            </div>
            {(family?.suggestions || []).map((s: any) => (
              <div key={s.id} className="rounded-xl bg-slate-50 px-3 py-2 text-xs flex flex-wrap justify-between gap-2">
                <span><b>{s.candidate_tsap_id}</b> — {s.note || "—"}</span>
                <span className="text-slate-500">{s.suggested_by}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {section === "privacy" && (
        <section className="mv-surface mv-surface__body space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-extrabold text-[#7A0C2E]">
                <LockKeyhole aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /> {te ? "గోప్యత సెంటర్ & DPDP డేటా ఎక్స్‌పోర్ట్" : "Privacy Center, Photo Permissions & DPDP Data Export"}
              </h2>
              <p className="text-xs text-slate-600 mt-1">
                {te
                  ? "మీ ప్రైవేట్ ఫోటోలను ఎవరు చూడవచ్చో నియంత్రించండి మరియు మీ ఖాతా డేటాను ఒకే క్లిక్‌తో JSON ఫైల్‌గా డౌన్‌లోడ్ చేసుకోండి."
                  : "Control who can view your private photos with expiring signed grants, and download a portable JSON copy of your own account records."}
              </p>
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() => void downloadDataExport()}
              className="rounded-2xl bg-[#7A0C2E] px-4 py-2.5 text-xs font-bold text-white shadow-sm disabled:opacity-50"
            >
              <Download aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /> {te ? "నా ఖాతా డేటా డౌన్‌లోడ్ (JSON)" : "Download My Data (JSON)"}
            </button>
          </div>

          <div className="space-y-2 border-t border-slate-100 pt-3">
            <h3 className="text-xs font-extrabold uppercase text-slate-500">
              {te ? "ప్రైవేట్ ఫోటో యాక్సెస్ రిక్వెస్ట్లు" : "Incoming Private Photo Access Requests"}
            </h3>
            {photoRead !== "ready" ? <div className="space-y-2">
              <p role={photoRead === "error" ? "alert" : "status"} className="text-xs text-slate-700">{photoRead === "error"
                ? (te ? "ఫోటో అనుమతుల వివరాలు లోడ్ కాలేదు. ఇది ఖాళీ ఫలితం కాదు. మళ్లీ ప్రయత్నించండి." : "Photo permissions could not be loaded. This is not an empty result. Please retry.")
                : (te ? "ఫోటో అనుమతుల వివరాలు లోడ్ అవుతున్నాయి…" : "Loading photo permissions…")}</p>
              {photoRead === "error" && <button type="button" className="min-h-11 rounded-xl border border-maroon px-4 py-2 font-bold text-maroon" onClick={() => void loadSection()}>{te ? "మళ్లీ ప్రయత్నించండి" : "Retry photo permissions"}</button>}
            </div> : (photoAccess?.incoming || []).length === 0 ? (
              <p className="text-xs text-slate-500">
                {te ? "ప్రస్తుతం ఫోటో యాక్సెస్ రిక్వెస్ట్లు లేవు." : "No incoming private photo access requests right now."}
              </p>
            ) : (
              <div className="space-y-2">
                {photoAccess.incoming.map((g: any) => (
                  <div key={g.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 text-xs">
                    <div>
                      <span className="font-mono font-bold text-[#7A0C2E]">{g.viewer_id}</span> • <span>{g.status}</span>
                      {g.note ? <span className="text-slate-600"> — {g.note}</span> : null}
                    </div>
                    <div className="flex gap-1.5">
                      {g.status === "pending" && (
                        <>
                          <button type="button" onClick={() => void respondPhotoGrant(g.id, "approved")} className="rounded-lg bg-emerald-700 px-3 py-1 font-bold text-white">
                            {te ? "ఆమోదించు (7 రోజులు)" : "Approve (7d)"}
                          </button>
                          <button type="button" onClick={() => void respondPhotoGrant(g.id, "declined")} className="rounded-lg border border-slate-300 px-3 py-1 font-bold text-slate-700">
                            {te ? "డిక్లైన్ చేయండి" : "Decline"}
                          </button>
                        </>
                      )}
                      {g.status === "approved" && (
                        <button type="button" onClick={() => void respondPhotoGrant(g.id, "revoked")} className="rounded-lg border border-rose-300 bg-rose-50 px-3 py-1 font-bold text-rose-800">
                          {te ? "వెంటనే రద్దు చేయి" : "Revoke Now"}
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      )}

      {section === "support" && (
        <section className="mv-surface mv-surface__body space-y-4">
          <div>
            <h2 className="text-base font-extrabold text-[#7A0C2E]">
              <Ticket aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /> {te ? "సభ్యుల సహాయ కేంద్రం (Support Tickets)" : "Member Support & Grievance Desk"}
            </h2>
            <p className="text-xs text-slate-600 mt-1">
              {te
                ? "చెల్లింపులు, వెరిఫికేషన్, గోప్యత లేదా సాంకేతిక సమస్యలపై టికెట్ నమోదు చేయండి."
                : "Raise a tracked support request for billing, verification, privacy/DPDP, or technical assistance."}
            </p>
          </div>

          <div className="grid gap-2 sm:grid-cols-3">
            <select
              value={tktCategory}
              onChange={(e) => setTktCategory(e.target.value)}
              aria-label={te ? "సమస్య రకం" : "Support category"}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs bg-white"
            >
              <option value="general">{te ? "సాధారణ సహాయం" : "General Help"}</option>
              <option value="billing">{te ? "చెల్లింపులు / క్రెడిట్లు" : "Billing & Credits"}</option>
              <option value="verification">{te ? "ప్రొఫైల్ వెరిఫికేషన్" : "Profile Verification"}</option>
              <option value="privacy_dpdp">{te ? "గోప్యత / DPDP రిక్వెస్ట్" : "Privacy / DPDP Request"}</option>
              <option value="technical">{te ? "సాంకేతిక సమస్య" : "Technical Issue"}</option>
            </select>
            <input
              value={tktSubject}
              onChange={(e) => setTktSubject(e.target.value)}
              placeholder={te ? "విషయం (Subject)…" : "Short subject…"}
              aria-label={te ? "టికెట్ విషయం" : "Ticket subject"}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs sm:col-span-2"
            />
          </div>
          <textarea
            value={tktMessage}
            onChange={(e) => setTktMessage(e.target.value)}
            rows={3}
            placeholder={te ? "మీ సమస్యను వివరంగా రాయండి…" : "Describe how our team can help…"}
            aria-label={te ? "టికెట్ వివరాలు" : "Ticket details"}
            className="w-full rounded-xl border border-slate-200 p-3 text-xs"
          />
          <button
            type="button"
            disabled={busy || ticketRead !== "ready"}
            onClick={() => void submitTicket()}
            className="rounded-xl bg-[#7A0C2E] px-5 py-2.5 text-xs font-bold text-white disabled:opacity-50"
          >
            {te ? "టికెట్ పంపండి" : "Submit Support Ticket"}
          </button>

          {/* One region for the whole read: the loading line used to unmount
              with the spinner, so the panel announced the start and never the
              end. */}
          <ListStatusAnnouncer
            testId="status-support-tickets"
            state={ticketRead === "loading" ? "loading" : ticketRead === "error" ? "error" : "ready"}
            loading={te ? "మీ టికెట్లు లోడ్ అవుతున్నాయి…" : "Loading your tickets…"}
            loaded={
              tickets.length === 0
                ? te ? "టికెట్లు లోడ్ అయ్యాయి. ఇప్పుడు టికెట్లు లేవు." : "Tickets loaded. There are none right now."
                : te ? `టికెట్లు లోడ్ అయ్యాయి: ${tickets.length}.` : `Tickets loaded: ${tickets.length}.`
            }
          />
          {ticketRead === "error" && (
            <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
              <p>{te ? "మీ టికెట్లు లోడ్ కాలేదు. ఇది ఖాళీ ఫలితం కాదు. మళ్లీ పంపే ముందు రీలోడ్ చేయండి." : "Your tickets could not be loaded. This is not an empty result. Reload before submitting again."}</p>
              <button type="button" onClick={() => void loadSection()} className="mt-2 min-h-11 rounded-lg border border-amber-500 px-3 font-bold">{te ? "టికెట్లు మళ్లీ లోడ్ చేయండి" : "Retry tickets"}</button>
            </div>
          )}
          {ticketRead === "ready" && tickets.length === 0 && <p className="text-xs text-slate-500">{te ? "మీ ఖాతాలో సపోర్ట్ టికెట్లు లేవు." : "No support tickets in your account."}</p>}
          {ticketRead === "ready" && tickets.length > 0 && (
            <div className="space-y-2 border-t border-slate-100 pt-3">
              {tickets.map((t) => (
                <div key={t.ticket_id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                  <div className="flex items-start justify-between gap-2 font-bold">
                    <span className="text-[#7A0C2E]">{t.ticket_id} — {t.subject}</span>
                    <span className="shrink-0 whitespace-nowrap rounded-full bg-white border px-2 py-0.5 text-[10px] uppercase">{t.status}</span>
                  </div>
                  {(t.messages || []).map((m: any, idx: number) => (
                    <div key={idx} className="text-[11px] text-slate-700">
                      <b>{m.sender === "staff" ? "Support" : "You"}:</b> {m.text}
                    </div>
                  ))}
                </div>
              ))}
            </div>
          )}

          {/* The team's answer to a question raised in the help chat. For a member with no email
              this is the only route that exists: the reply cannot be mailed, so it is read here. */}
          <div className="space-y-2 border-t border-slate-100 pt-3">
            <h3 className="text-sm font-extrabold text-[#7A0C2E]">
              {te ? "సహాయ చాట్ టికెట్లు" : "Help chat requests"}
            </h3>
            <p className="text-[11px] text-slate-600">
              {te
                ? "మీరు సహాయ చాట్ లో అడిగిన ప్రశ్నలు. మా answer ఇక్కడ కనిపిస్తుంది."
                : "Questions you raised in the help chat. Our answer appears here."}
            </p>
            {chatRead === "loading" && <p role="status" className="text-xs text-slate-600">{te ? "లోడ్ అవుతున్నాయి…" : "Loading…"}</p>}
            {chatRead === "error" && (
              <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                <p>{te ? "చాట్ టికెట్లు లోడ్ కాలేదు. ఇది ఖాళీ ఫలితం కాదు." : "Your help chat requests could not be loaded. This is not an empty result."}</p>
                <button type="button" onClick={() => void loadSection()} className="mt-2 min-h-11 rounded-lg border border-amber-500 px-3 font-bold">{te ? "మళ్లీ లోడ్ చేయండి" : "Retry"}</button>
              </div>
            )}
            {chatRead === "ready" && chatTickets.length === 0 && (
              <p className="text-xs text-slate-500">{te ? "చాట్ టికెట్లు లేవు." : "No help chat requests."}</p>
            )}
            {chatRead === "ready" && chatTickets.length > 0 && (
              <div className="space-y-2">
                {chatTickets.map((t) => (
                  <div key={t.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                    <div className="flex items-start justify-between gap-2 font-bold">
                      <span className="text-[#7A0C2E]">{t.id} — {t.topic}</span>
                      <span className="shrink-0 whitespace-nowrap rounded-full bg-white border px-2 py-0.5 text-[10px] uppercase">{t.status}</span>
                    </div>
                    {t.note && <div className="text-[11px] text-slate-700"><b>{te ? "మీరు" : "You"}:</b> {t.note}</div>}
                    {t.replies.map((r, idx) => (
                      <div key={`${t.id}-r-${idx}`} className="text-[11px] text-slate-900">
                        <b>{te ? "మా team" : "Support"}:</b> {r.text}
                        <span className="ml-2 text-[10px] text-slate-500">{r.at.slice(0, 10)}</span>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
