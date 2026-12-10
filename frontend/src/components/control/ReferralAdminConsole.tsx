"use client";

/**
 * Referral program admin console (plan v2.3 step 9c).
 * Covers the step-9 admin surface under /control:
 * overview (budget + pending), review queue + flag clear, cluster bans,
 * finance adjustments, reward-mint kill switch, and the lower-only
 * amount/bonus config (step 9b endpoints).
 * Money figures are integer paise from the API; rendered as rupees.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { useLocaleRouter } from "@/lib/locale-navigation";
import { useLang } from "@/lib/lang";
import { readApiJson } from "@/lib/api";

type Me = { role: string; username: string; csrf: string };

type Budget = {
  month: string; month_used_paise: number; month_cap_paise: number; month_remaining_paise: number;
  day: string; day_used_paise: number; day_cap_paise: number; day_remaining_paise: number;
};
type Pending = { pending_count: number; pending_paise: number };
type Overview = {
  budget: Budget; pending: Pending; active_bans: number;
  flagged_members: number; rewards_killed: boolean; role: string;
};
type FlagRow = { member: string; flag: string; note: string | null; created_at: string; cleared_at: string | null };
type FlaggedMember = {
  member: string; flags: FlagRow[]; count: number;
  balance: { available_paise: number; pending_paise: number; holdback_paise?: number };
};
type Ban = {
  ban_id: string; kind: string; value: string; reason: string;
  created_by: string; created_at: string; lifted_at: string | null; lifted_by: string | null;
};
type ConfigRow = { key: string; value_paise: number; effective_day: string; set_by: string; set_at: string; reason: string };
type Config = {
  as_of: string; hard_caps_paise: Record<string, number>;
  effective_today_paise: Record<string, number>; scheduled: ConfigRow[]; role: string;
};

const ACHIEVEMENT_LEVELS = [5, 10, 15, 25, 50, 100];
const CONFIG_KEYS = ["commission_paise", ...ACHIEVEMENT_LEVELS.map((n) => `achievement:${n}`)];
const BAN_KINDS = ["member", "phone", "device_hash", "payer_instrument", "payout_destination"];

export default function ReferralAdminConsole({ me }: { me: Me }) {
  const te = useLang().lang === "te";
  const tr = useCallback((a: string, b: string) => (te ? a : b), [te]);
  const router = useLocaleRouter();
  const owner = me.role === "owner";
  const financeAccess = owner || me.role === "finance";
  const canWrite = ["owner", "worker", "moderator", "support"].includes(me.role);

  const [overview, setOverview] = useState<Overview | null>(null);
  const [flagged, setFlagged] = useState<FlaggedMember[]>([]);
  const [bans, setBans] = useState<Ban[]>([]);
  const [showAllBans, setShowAllBans] = useState(false);
  const [config, setConfig] = useState<Config | null>(null);
  const [loadError, setLoadError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState("");
  const sequence = useRef(0);

  const inr = (paise: number) =>
    `₹${(paise / 100).toLocaleString(te ? "te-IN" : "en-IN", { maximumFractionDigits: 2 })}`;

  const api = useCallback(async <T,>(path: string, init?: RequestInit): Promise<T> => {
    const r = await fetch(path, { credentials: "include", cache: "no-store", ...init });
    if (r.status === 401) {
      // Expired session: back to the control login, never a dead panel.
      router.push("/control/login");
      throw new Error("session expired");
    }
    const d = await readApiJson<Record<string, unknown>>(r);
    if (!r.ok || d.success !== true) {
      const detail = typeof d.detail === "string" ? d.detail : `HTTP ${r.status}`;
      throw new Error(detail);
    }
    return d as T;
  }, [router]);

  const post = useCallback(<T,>(path: string, body: Record<string, unknown>) =>
    api<T>(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Control-CSRF": me.csrf },
      body: JSON.stringify(body),
    }), [api, me.csrf]);

  const load = useCallback(async () => {
    const id = ++sequence.current;
    setLoadError("");
    try {
      const [ov, rv, bn, cf] = await Promise.all([
        api<Overview & { success: boolean }>("/api/control/referral/overview"),
        api<{ flagged: FlaggedMember[] }>("/api/control/referral/review"),
        api<{ bans: Ban[] }>(`/api/control/referral/bans${showAllBans ? "?active=all" : ""}`),
        api<Config & { success: boolean }>("/api/control/referral/config"),
      ]);
      if (id !== sequence.current) return;
      setOverview(ov); setFlagged(rv.flagged || []); setBans(bn.bans || []); setConfig(cf);
    } catch (e) {
      if (id === sequence.current) setLoadError(e instanceof Error ? e.message : "load");
    }
  }, [api, showAllBans]);

  useEffect(() => { void load(); }, [load]);

  const act = useCallback(async (key: string, fn: () => Promise<unknown>, ok: string) => {
    setBusy(key); setNote("");
    try { await fn(); setNote(ok); await load(); }
    catch (e) { setNote(`${tr("ఫెయిల్ అయింది", "Failed")}: ${e instanceof Error ? e.message : "error"}`); }
    finally { setBusy(""); }
  }, [load, tr]);

  // ---- amount config form (owner only) ----
  const [cfgKey, setCfgKey] = useState("commission_paise");
  const [cfgRupees, setCfgRupees] = useState("");
  const [cfgReason, setCfgReason] = useState("");
  const submitConfig = () => {
    const rupees = Number(cfgRupees);
    if (!Number.isFinite(rupees) || rupees <= 0) { setNote(tr("సరైన మొత్తం ఇవ్వండి", "Enter a valid amount")); return; }
    void act("config", () => post("/api/control/referral/config", {
      key: cfgKey, value_paise: Math.round(rupees * 100), reason: cfgReason.trim(),
    }), tr("కొత్త మొత్తం రేపు (UTC) నుండి పని చేస్తుంది", "New amount takes effect the next UTC day"));
  };

  // ---- ban form ----
  const [banKind, setBanKind] = useState("member");
  const [banValue, setBanValue] = useState("");
  const [banReason, setBanReason] = useState("");

  // ---- adjust form (finance only) ----
  const [adjMember, setAdjMember] = useState("");
  const [adjRupees, setAdjRupees] = useState("");
  const [adjReason, setAdjReason] = useState("");
  // One adjust_id per INTENT: regenerated when member/amount changes, reused
  // across retries (a lost response must never double-credit), regenerated
  // on success. crypto.randomUUID needs a secure context; fall back on LAN.
  const adjustId = useRef("");
  const newAdjustId = () => {
    adjustId.current = typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `adj-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  };
  useEffect(() => { newAdjustId(); }, [adjMember, adjRupees]);
  const submitAdjust = () => {
    const rupees = Number(adjRupees);
    const paise = Math.round(rupees * 100);
    if (!adjMember.trim() || !Number.isFinite(rupees) || paise === 0) {
      setNote(tr("సభ్యుడు మరియు సున్నా కాని మొత్తం ఇవ్వండి", "Enter a member and a non-zero amount")); return;
    }
    const ok = window.confirm(tr(
      `${adjMember.trim()} wallet లోకి ₹${(paise / 100).toFixed(2)} ${paise > 0 ? "credit" : "debit"} చేయాలా? ఇది వెంటనే available లోకి వస్తుంది.`,
      `${paise > 0 ? "Credit" : "Debit"} ₹${(paise / 100).toFixed(2)} to ${adjMember.trim()}? It folds into available immediately.`));
    if (!ok) return;
    void act("adjust", async () => {
      await post("/api/control/referral/adjust", {
        member_id: adjMember.trim(), amount_paise: paise,
        reason: adjReason.trim(), adjust_id: adjustId.current,
      });
      newAdjustId();
    }, tr("సర్దుబాటు రికార్డ్ అయింది", "Adjustment recorded"));
  };

  // Keyed member:flag - the same engine flag lands on many members at once,
  // so a per-flag key would cross-submit reasons and cross-disable buttons.
  const [flagReasons, setFlagReasons] = useState<Record<string, string>>({});

  const configLabel = (k: string) =>
    k === "commission_paise"
      ? tr("commission (పేమెంట్ referral)", "commission (per paid referral)")
      : tr(`బోనస్ ${k.split(":")[1]} చెల్లింపు referrals వద్ద`, `bonus at ${k.split(":")[1]} paid referrals`);

  if (loadError) {
    return (
      <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
        {tr("రిఫరల్ అడ్మిన్ లోడ్ కాలేదు. ఇది ఖాళీ అని కాదు.", "Referral admin could not be loaded. This is not an empty result.")} ({loadError})
        <button type="button" className="ml-3 min-h-11 underline" onClick={() => void load()}>{tr("మళ్లీ ప్రయత్నించండి", "Retry")}</button>
      </div>
    );
  }
  if (!overview || !config) {
    return <div role="status" className="p-4 text-sm text-slate-600">{tr("రిఫరల్ అడ్మిన్ లోడ్ అవుతోంది…", "Loading referral admin…")}</div>;
  }

  return (
    <div className="flex flex-col gap-6">
      {note && <div role="status" className="rounded-xl border border-slate-300 bg-white p-3 text-sm">{note}</div>}

      {/* Overview */}
      <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {[
          [tr("నెల బడ్జెట్ వాడుక", "Month budget used"), `${inr(overview.budget.month_used_paise)} / ${inr(overview.budget.month_cap_paise)}`],
          [tr("ఈ రోజు cap వాడుక (UTC)", "Today cap used (UTC)"), `${inr(overview.budget.day_used_paise)} / ${inr(overview.budget.day_cap_paise)}`],
          [tr("పెండింగ్ రివార్డులు", "Pending rewards"), `${overview.pending.pending_count} · ${inr(overview.pending.pending_paise)}`],
          [tr("చురుకు bans", "Active bans"), String(overview.active_bans)],
          [tr("Review లో సభ్యులు", "Members in review"), String(overview.flagged_members)],
          [tr("రివార్డుల kill switch", "Rewards kill switch"), overview.rewards_killed ? tr("ఆపివేయబడింది", "PAUSED") : tr("అమలులో", "Active")],
        ].map(([label, value]) => (
          <div key={label} className="rounded-xl border border-gold/30 bg-white p-3">
            <div className="text-xs text-slate-500">{label}</div>
            <div className="mt-1 text-sm font-semibold">{value}</div>
          </div>
        ))}
      </section>

      {/* Kill switch (owner) */}
      <section className="rounded-xl border border-gold/30 bg-white p-4">
        <h3 className="text-sm font-semibold">{tr("రివార్డుల kill switch", "Rewards kill switch")}</h3>
        <p className="mt-1 text-xs text-slate-500">
          {tr("ఇది admin switch స్టేటస్ మాత్రమే: కొత్త rewards mint అవడం ఆపివేస్తుంది, clawbacks ఎప్పుడూ ఆగవు. ప్రధాన env flag ఆఫ్ లో ఉంటే ఈ switch తెరిచినా rewards mint అవ్వు. Checkout లైవ్ అయ్యే వరకు referrals మాత్రమే track మాత్రమే.",
              "This is the admin switch only: it pauses new reward mints and never gates clawbacks. When the master env flag is off, nothing mints even with this switch on. Until checkout is live, referrals only track and nothing credits.")}
        </p>
        {owner && (
          <button type="button" disabled={busy === "kill"} onClick={() =>
            void act("kill", () => post("/api/control/referral/kill-switch", { killed: !overview.rewards_killed }),
              overview.rewards_killed ? tr("Rewards తిరిగి ప్రారంభమయ్యాయి", "Rewards resumed") : tr("Rewards ఆపివేయబడ్డాయి", "Rewards paused"))}
            className={`mt-3 min-h-11 rounded-lg px-4 text-sm font-semibold text-white ${overview.rewards_killed ? "bg-emerald-600" : "bg-red-600"}`}>
            {busy === "kill" ? "…" : overview.rewards_killed ? tr("Rewards తిరిగి స్టార్ట్ చేయండి", "Resume reward mints") : tr("Rewards ఆఫ్ చేయండి", "Pause reward mints")}
          </button>
        )}
      </section>

      {/* Amount config */}
      <section className="rounded-xl border border-gold/30 bg-white p-4">
        <h3 className="text-sm font-semibold">{tr("మొత్తాల config (తగ్గించడం మాత్రమే)", "Amount config (lower-only)")}</h3>
        <p className="mt-1 text-xs text-slate-500">
          {tr("కొత్త మొత్తం ప్రస్తుత అమలులో ఉన్న దాని కంటే తక్కువగా ఉండాలి; రేపు (UTC) నుండి పని చేస్తుంది; గత ledger rows మారవు.",
              "A new amount must be below the current effective value; it takes effect the next UTC day; past ledger rows never change.")}
        </p>
        <table className="mt-3 w-full text-sm">
          <thead><tr className="text-left text-xs text-slate-500">
            <th className="py-1">{tr("కీ", "Key")}</th><th>{tr("ఈరోజు అమలులో", "Effective today")}</th><th>{tr("గరిష్ట cap", "Hard cap")}</th>
          </tr></thead>
          <tbody>
            {CONFIG_KEYS.map((k) => (
              <tr key={k} className="border-t border-slate-100">
                <td className="py-1 font-mono text-xs">{configLabel(k)}</td>
                <td>{inr(config.effective_today_paise[k] ?? config.hard_caps_paise[k])}</td>
                <td className="text-slate-500">{inr(config.hard_caps_paise[k])}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {config.scheduled.length > 0 && (
          <div className="mt-3">
            <div className="text-xs font-semibold text-slate-600">{tr("షెడ్యూల్ చేసిన మార్పులు", "Scheduled changes")}</div>
            {config.scheduled.map((s) => (
              <div key={`${s.key}-${s.effective_day}`} className="mt-1 text-xs text-slate-600">
                {configLabel(s.key)} → {inr(s.value_paise)} {tr("నుండి", "from")} {s.effective_day} · {s.set_by}{s.reason ? ` · ${s.reason}` : ""}
              </div>
            ))}
          </div>
        )}
        {owner && (
          <div className="mt-4 flex flex-wrap items-end gap-2">
            <label className="text-xs">{tr("కీ", "Key")}
              <select value={cfgKey} onChange={(e) => setCfgKey(e.target.value)} className="mt-1 block min-h-11 rounded-lg border border-slate-300 px-2 text-sm">
                {CONFIG_KEYS.map((k) => <option key={k} value={k}>{k}</option>)}
              </select>
            </label>
            <label className="text-xs">{tr("కొత్త మొత్తం (₹)", "New amount (₹)")}
              <input value={cfgRupees} onChange={(e) => setCfgRupees(e.target.value)} inputMode="decimal" placeholder="0" className="mt-1 block min-h-11 w-28 rounded-lg border border-slate-300 px-2 text-sm" />
            </label>
            <label className="text-xs">{tr("కారణం", "Reason")}
              <input value={cfgReason} onChange={(e) => setCfgReason(e.target.value)} className="mt-1 block min-h-11 w-56 rounded-lg border border-slate-300 px-2 text-sm" />
            </label>
            <button type="button" disabled={busy === "config" || !cfgReason.trim()} onClick={submitConfig}
              className="min-h-11 rounded-lg bg-slate-800 px-4 text-sm font-semibold text-white disabled:opacity-50">
              {busy === "config" ? "…" : tr("షెడ్యూల్ చేయండి", "Schedule change")}
            </button>
          </div>
        )}
      </section>

      {/* Review queue */}
      <section className="rounded-xl border border-gold/30 bg-white p-4">
        <h3 className="text-sm font-semibold">{tr("Review క్యూ (engine flags)", "Review queue (engine flags)")}</h3>
        <p className="mt-1 text-xs text-slate-500">
          {tr("Refund-rate freeze లేదా early-cohort review లో ఉన్న సభ్యులు. Clear చేసినా threshold మళ్లీ దాటితే engine మళ్లీ flag వేస్తుంది.",
              "Members under a refund-rate freeze or early-cohort review. Clearing is manual; the engine re-arms on the next threshold crossing.")}
        </p>
        {flagged.length === 0 && <div className="mt-2 text-sm text-slate-500">{tr("ఇప్పుడు review లో ఎవరూ లేరు", "No members are in review right now.")}</div>}
        {flagged.map((f) => (
          <div key={f.member} className="mt-3 rounded-lg border border-slate-200 p-3">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="font-mono font-semibold">{f.member}</span>
              <span className="text-xs text-slate-500">
                {tr("ఎలిజిబిలిటీ referrals", "qualifying referrals")}: {f.count} · {tr("అందుబాటులో", "available")} {inr(f.balance.available_paise)} · {tr("పెండింగ్", "pending")} {inr(f.balance.pending_paise)} · {tr("హోల్డ్‌బ్యాక్", "holdback")} {inr(f.balance.holdback_paise ?? 0)}
              </span>
            </div>
            {f.flags.map((fl) => {
              const fkey = `${f.member}:${fl.flag}`;
              return (
                <div key={fkey} className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                  <span className="rounded bg-amber-100 px-2 py-1 font-semibold text-amber-900">{fl.flag}</span>
                  <span className="text-slate-500">{fl.created_at}{fl.note ? ` · ${fl.note}` : ""}</span>
                  {canWrite && (
                    <>
                      <input value={flagReasons[fkey] || ""} onChange={(e) => setFlagReasons((s) => ({ ...s, [fkey]: e.target.value }))}
                        placeholder={tr("కారణం", "Reason")} className="min-h-11 flex-1 rounded-lg border border-slate-300 px-2" />
                      <button type="button" disabled={busy === `flag-${fkey}` || !(flagReasons[fkey] || "").trim()} onClick={() =>
                        void act(`flag-${fkey}`, () => post(`/api/control/referral/member/${encodeURIComponent(f.member)}/flag-action`, {
                          action: "clear_flag", flag: fl.flag, reason: (flagReasons[fkey] || "").trim(),
                        }), tr("Flag clear చేశాం", "Flag cleared"))}
                        className="min-h-11 rounded-lg bg-slate-800 px-3 font-semibold text-white disabled:opacity-50">
                        {tr("Clear", "Clear")}
                      </button>
                    </>
                  )}
                </div>
              );
            })}
          </div>
        ))}
      </section>

      {/* Cluster bans */}
      <section className="rounded-xl border border-gold/30 bg-white p-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold">{tr("క్లస్టర్ bans", "Cluster bans")}</h3>
          <label className="flex items-center gap-1 text-xs text-slate-600">
            <input type="checkbox" checked={showAllBans} onChange={(e) => setShowAllBans(e.target.checked)} />
            {tr("Lifted కూడా చూపండి", "Show lifted too")}
          </label>
        </div>
        <p className="mt-1 text-xs text-slate-500">
          {tr("Ban ఒక identifier ను అనుసరిస్తుంది - అదే member/phone/device/instrument/destination షేర్ చేసే ఏ అకౌంట్‌కైనా వర్తిస్తుంది.",
              "A ban follows the identifier to every account that shares it.")}
        </p>
        {bans.length === 0 && <div className="mt-2 text-sm text-slate-500">{tr("చురుకు bans లేవు", "No active bans.")}</div>}
        {bans.map((b) => (
          <div key={b.ban_id} className="mt-2 flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 p-3 text-xs">
            <span className="rounded bg-slate-100 px-2 py-1 font-mono font-semibold">{b.kind}</span>
            {/* device_hash is fraud-gate material, never shown raw (house rule): mask it; lifting works by ban_id. */}
            <span className="font-mono">{b.kind === "device_hash" ? `${b.value.slice(0, 6)}…` : b.value}</span>
            <span className="text-slate-500">{b.reason} · {b.created_by} · {b.created_at}</span>
            {b.lifted_at
              ? <span className="rounded bg-emerald-100 px-2 py-1 text-emerald-900">{tr("డిలీట్ అయింది", "Lifted")} {b.lifted_at}</span>
              : canWrite && (
                <button type="button" disabled={busy === `lift-${b.ban_id}`} onClick={() =>
                  void act(`lift-${b.ban_id}`, () => post(`/api/control/referral/bans/${encodeURIComponent(b.ban_id)}/lift`, { reason: "lifted via console" }),
                    tr("Ban lift చేశాం", "Ban lifted"))}
                  className="min-h-11 rounded-lg bg-red-600 px-3 font-semibold text-white disabled:opacity-50">
                  {tr("Lift", "Lift")}
                </button>
              )}
          </div>
        ))}
        {canWrite && (
          <div className="mt-4 flex flex-wrap items-end gap-2">
            <label className="text-xs">{tr("రకం", "Kind")}
              <select value={banKind} onChange={(e) => setBanKind(e.target.value)} className="mt-1 block min-h-11 rounded-lg border border-slate-300 px-2 text-sm">
                {BAN_KINDS.map((k) => <option key={k} value={k}>{k}</option>)}
              </select>
            </label>
            <label className="text-xs">{tr("Identifier", "Identifier")}
              <input value={banValue} onChange={(e) => setBanValue(e.target.value)} className="mt-1 block min-h-11 w-48 rounded-lg border border-slate-300 px-2 text-sm" />
            </label>
            <label className="text-xs">{tr("కారణం", "Reason")}
              <input value={banReason} onChange={(e) => setBanReason(e.target.value)} className="mt-1 block min-h-11 w-56 rounded-lg border border-slate-300 px-2 text-sm" />
            </label>
            <button type="button" disabled={busy === "ban" || !banValue.trim() || !banReason.trim()} onClick={() =>
              void act("ban", () => post("/api/control/referral/bans", { kind: banKind, value: banValue.trim(), reason: banReason.trim() }),
                tr("Ban రికార్డ్ అయింది", "Ban recorded"))}
              className="min-h-11 rounded-lg bg-red-600 px-4 text-sm font-semibold text-white disabled:opacity-50">
              {busy === "ban" ? "…" : tr("Ban చేయండి", "Ban")}
            </button>
          </div>
        )}
      </section>

      {/* Finance adjustment */}
      {financeAccess && (
        <section className="rounded-xl border border-gold/30 bg-white p-4">
          <h3 className="text-sm font-semibold">{tr("Wallet సర్దుబాటు (finance)", "Wallet adjustment (finance)")}</h3>
          <p className="mt-1 text-xs text-slate-500">
            {tr("సానుకూల మొత్తం credit, ప్రతికూల మొత్తం debit; వెంటనే available లోకి వస్తుంది. Idempotent.",
                "A positive amount credits, a negative debits; it folds into available immediately. Idempotent.")}
          </p>
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <label className="text-xs">{tr("సభ్య ID", "Member ID")}
              <input value={adjMember} onChange={(e) => setAdjMember(e.target.value)} placeholder="TSAP-…" className="mt-1 block min-h-11 w-40 rounded-lg border border-slate-300 px-2 text-sm" />
            </label>
            <label className="text-xs">{tr("మొత్తం (₹, ±)", "Amount (₹, ±)")}
              <input value={adjRupees} onChange={(e) => setAdjRupees(e.target.value)} inputMode="decimal" className="mt-1 block min-h-11 w-28 rounded-lg border border-slate-300 px-2 text-sm" />
            </label>
            <label className="text-xs">{tr("కారణం", "Reason")}
              <input value={adjReason} onChange={(e) => setAdjReason(e.target.value)} className="mt-1 block min-h-11 w-56 rounded-lg border border-slate-300 px-2 text-sm" />
            </label>
            <button type="button" disabled={busy === "adjust" || !adjReason.trim()} onClick={submitAdjust}
              className="min-h-11 rounded-lg bg-slate-800 px-4 text-sm font-semibold text-white disabled:opacity-50">
              {busy === "adjust" ? "…" : tr("సర్దుబాటు చేయండి", "Post adjustment")}
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
