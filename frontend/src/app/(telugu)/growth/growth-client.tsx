"use client";

/**
 * /growth — OPS + GROWTH DASHBOARD (admin/matcher ki)
 * ==================================================
 * Entha mandi vacharu? (visits) → Entha mandi number icharu? (leads)
 * → Entha mandi profiles ayyaru? (inventory) → WhatsApp queue ela undi? (anti-ban)
 * Ee screen chusi admin rojuki 10 nimushalalo follow-up cheyyali.
 */
import { apiDisplayMessage, authHeaders, getAdminKey, setAdminKey, readApiJson } from "@/lib/api";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import Link from "@/components/LocaleLink";
import { Duo, duo } from "@/lib/duo";
import { useLang } from "@/lib/lang";

type Stats = Record<string, any>;

function metric(value: unknown, suffix = ""): string {
  return typeof value === "number" && Number.isFinite(value) ? `${value}${suffix}` : "-";
}

function KPI({ label, value, sub, tone = "maroon" }: { label: string; value: ReactNode; sub?: string; tone?: "maroon" | "gold" }) {
  return (
    <div className="bg-white rounded-2xl border border-gold/25 p-4">
      <div className="text-[11px] text-gray-500">{label}</div>
      <div className={`text-2xl font-bold ${tone === "gold" ? "text-[#8a6d1a]" : "text-maroon"}`}>{value}</div>
      {sub && <div className="text-[10px] text-gray-500 mt-0.5">{sub}</div>}
    </div>
  );
}

export default function GrowthPage() {
  const { lang } = useLang();
  const te = lang === "te";
  const [stats, setStats] = useState<Stats | null>(null);
  const [inv, setInv] = useState<Stats | null>(null);
  const [wa, setWa] = useState<Stats | null>(null);
  const [leads, setLeads] = useState<Stats[]>([]);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");
  const [keyInput, setKeyInput] = useState("");
  const [keySaved, setKeySaved] = useState(false);
  const [needsAdminKey, setNeedsAdminKey] = useState(false);
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsNetworkError, setStatsNetworkError] = useState(false);
  const loadSequence = useRef(0);

  useEffect(() => { try { setKeyInput(getAdminKey()); setKeySaved(Boolean(getAdminKey())); } catch { /* ignore */ } }, []);

  const saveKey = () => {
    setAdminKey(keyInput.trim());
    setKeySaved(Boolean(keyInput.trim()));
    setNote(keyInput.trim() ? (te ? "✅ Admin key save అయ్యింది — ఇప్పుడు leads data వస్తుంది" : "✅ Admin key saved — leads data will load") : (te ? "⚠️ Key ఖాళీగా ఉంది" : "⚠️ Key is empty"));
    load();
  };

  const load = useCallback(async () => {
    const sequence = ++loadSequence.current;
    setStatsLoading(true);
    setStatsNetworkError(false);
    setStats(null);
    setInv(null); setWa(null);
    setLeads([]);
    setNeedsAdminKey(false);
    try {
      const [s, i, w, l] = await Promise.all([
        fetch("/api/leads/stats", { headers: authHeaders(true) }).then(async (r) => ({ ok: r.ok, status: r.status, data: await readApiJson(r) })),
        // Inventory is staff data (pending reviews, recorded checks): the server
        // refuses it without the admin credential, exactly like leads.
        fetch("/api/inventory", { headers: authHeaders(true) }).then(async r => ({ok:r.ok,data:await readApiJson(r)})),
        fetch("/api/wa/status", { headers: authHeaders(true) }).then(async r => ({ok:r.ok,data:await readApiJson(r)})),
        fetch("/api/leads?limit=30", { headers: authHeaders(true) }).then(async (r) => ({ ok: r.ok, status: r.status, data: await readApiJson(r) })),
      ]);
      if (sequence !== loadSequence.current) return;
      const validStats = s.ok && s.data && typeof s.data === "object" && !Array.isArray(s.data) && !s.data.detail && s.data.success !== false;
      setStats(validStats ? s.data : null);
      setInv(i.ok && i.data?.success !== false && !i.data?.detail ? i.data : null); setWa(w.ok && w.data?.success !== false && !w.data?.detail ? w.data : null);
      setLeads(l.ok && Array.isArray(l.data?.items) ? l.data.items : []);
      setNeedsAdminKey([401, 403].includes(s.status) || [401, 403].includes(l.status));
    } catch {
      if (sequence !== loadSequence.current) return;
      setStatsNetworkError(true);
    } finally {
      if (sequence === loadSequence.current) setStatsLoading(false);
    }
  }, [te]);

  useEffect(() => { load(); }, [load]);

  const followup = async (id: string) => {
    setBusy(id);
    try {
      const response = await fetch(`/api/leads/followup/${encodeURIComponent(id)}`, { method: "POST", headers: authHeaders(true) });
      const d = await readApiJson(response);
      if (!response.ok || d.success === false) throw new Error(apiDisplayMessage(d, te, te ? "Follow-up queue కాలేదు." : "Follow-up was not queued."));
      setNote(apiDisplayMessage(d, te, te ? "తర్వాత సంప్రదించడానికి క్యూలో పెట్టాం; సందేశం చేరిందని నిర్ధారణ లేదు." : "Follow-up queued; delivery is not confirmed."));
      load();
    } catch (error: any) { setNote(error?.message || (te ? "Follow-up పంపలేదు" : "Follow-up not sent")); }
    setBusy("");
  };

  const waAction = async (path: string) => {
    const d = await fetch(path, { method: "POST" }).then((r) => readApiJson(r));
    setNote(apiDisplayMessage(d, te, te ? "యాక్షన్ పూర్తయింది." : "The action was completed."));
    load();
  };

  const ab = wa?.antiban || {};

  return (
    <div className="min-h-dvh bg-cream pb-16">
      {/* 🔐 WAVE 9 — admin key card: /api/leads* lo phone numbers unnayi (PII) → key tho matrame */}
      <div className="max-w-6xl mx-auto px-4 pt-4">
        <div className={`rounded-2xl border p-4 ${needsAdminKey ? "border-rose-300 bg-rose-50" : "border-gold/30 bg-white"}`}>
          <div className="text-[13px] font-bold text-maroon">🔐 Admin key (leads PII lock)</div>
          <p className="mt-1 text-[12px] text-gray-700">
{te ? <>Leads list + stats లో customer phone numbers ఉంటాయి — కాబట్టి ఇవి <b>admin key</b> తోనే వస్తాయి.
            Server లో <code>ADMIN_KEY</code> env పెట్టండి, అదే ఇక్కడ paste చెయ్యండి (ఈ browser లో save అవుతుంది; admin API requests తో server కి పంపుతాం).</> : <>Leads list + stats contain customer phone numbers — so they come only with <b>admin key</b>.
            Put <code>ADMIN_KEY</code> env on server, paste it here (saved in this browser and sent to the server with admin API requests).</>}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <input aria-label="Admin key" type="password" value={keyInput} onChange={(e) => setKeyInput(e.target.value)}
              placeholder="ADMIN_KEY…" className="rounded-xl border border-maroon/25 px-3 py-2 text-[12px] font-mono w-64" />
            <button type="button" onClick={saveKey} className="rounded-xl bg-[#7A0C2E] px-4 py-2 text-[12px] font-bold text-white">💾 Save key</button>
            <button type="button" onClick={() => load()} className="rounded-xl border border-maroon/25 px-4 py-2 text-[12px] font-bold text-maroon">🔄 Reload</button>
            {keySaved && <span className="text-[11px] text-emerald-700">{te ? <>✅ key save అయ్యింది</> : <>✅ key saved</>}</span>}
          </div>
          {needsAdminKey && <p className="mt-2 text-[12px] font-semibold text-rose-700">{te ? "⚠️ Admin access కావాలి — సరైన key save చేసి మళ్లీ reload చెయ్యండి." : "⚠️ Admin access required. Save a valid key and reload."}</p>}
        </div>
      </div>
      <div className="maroon-gradient text-white">
        <div className="max-w-6xl mx-auto px-4 py-8">
          <div className="text-[11px] font-bold bg-white/10 border border-white/20 rounded-full px-3 py-1 inline-block">
            📈 Growth + Ops dashboard
          </div>
          <h1 className="mt-3 text-2xl md:text-3xl font-bold"><Duo en="Site traffic → Leads → Profiles" te="సందర్శకులు → లీడ్స్ → ప్రొఫైళ్లు" /></h1>
          <p className="mt-2 max-w-3xl text-[13px] opacity-90">
            {te
              ? "ఈ పేజీలో నమోదైన సందర్శకుల కదలికలు, ఆసక్తి ఉన్నవారి వివరాలు మాత్రమే కనిపిస్తాయి. వారు అనుమతి ఇచ్చినప్పుడే తర్వాత సంప్రదించండి; క్యూలో పెట్టడం అంటే సందేశం చేరిందని నిర్ధారణ కాదు."
              : "This dashboard shows recorded visitor activity and leads. Queue follow-ups only when contact consent is recorded; queueing does not confirm delivery."}
          </p>
          <div className="mt-3 flex flex-wrap gap-2 text-[12px]">
            <button type="button" onClick={load} className="px-4 py-2 rounded-full gold-gradient text-maroon font-bold">🔄 Refresh</button>
            <Link href="/admin" className="px-4 py-2 rounded-full bg-white/10 border border-white/25 font-bold">Admin panel</Link>
            <Link href="/matches" className="px-4 py-2 rounded-full bg-white/10 border border-white/25 font-bold">Matches</Link>
          </div>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 py-6 space-y-5">
        {statsNetworkError && <div role="alert" className="text-sm text-rose-700">{te ? "సర్వర్‌కు కనెక్ట్ అవ్వలేదు — మళ్లీ ప్రయత్నించండి." : "API unreachable. Try again."}</div>}
        {note && <div className="bg-amber-50 border border-amber-200 text-amber-900 rounded-2xl px-4 py-3 text-[13px]">{note}</div>}

        {!stats ? (
          <div role="status" className="text-gray-500 text-sm">{statsLoading ? (te ? "Load అవుతుంది…" : "Loading…") : (te ? "స్టాట్స్ అందుబాటులో లేవు. Admin access చెక్ చేసి మళ్లీ ప్రయత్నించండి." : "Statistics unavailable. Check admin access and try again.")}</div>
        ) : (
          <>
            {/* ---- KPI row ---- */}
            <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
              <KPI label="Visits (total)" value={metric(stats.visits_total)} sub={te ? `ఈ రోజు: ${metric(stats.visits_today)}` : `today: ${metric(stats.visits_today)}`} />
              <KPI label="Unique visitors" value={metric(stats.visitors_unique)} sub="IP+device hash" />
              <KPI label="Leads" value={metric(stats.leads_total)} sub={te ? `కొత్తవి: ${metric(stats.leads_new)}` : `new: ${metric(stats.leads_new)}`} tone="gold" />
              <KPI label="Lead conversion" value={metric(stats.conversion, "%")} sub="unique visitors → leads" tone="gold" />
              <KPI label="Member profiles" value={metric(inv?.total_profiles)} sub={`${metric(inv?.approved_profiles)} approved · ${metric(inv?.pending_profiles)} pending`} />
              <KPI label="WhatsApp sent" value={metric(wa?.sent_total)} sub={wa?.whatsapp_mode === "off" ? "mode: off (offline)" : `mode: ${wa?.whatsapp_mode || "unknown"}`} />
            </div>

            {/* Factual member coverage; no synthetic launch target. */}
            {inv && (
              <section aria-labelledby="member-coverage-heading" className="rounded-2xl border border-gold/25 bg-white p-4">
                <h2 id="member-coverage-heading" className="text-[15px] font-bold text-maroon">Member profile coverage</h2>
                <p className="mt-1 text-xs text-gray-600">Counts reflect persisted member records; this dashboard does not generate or seed example profiles.</p>
                <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
                  {[
                    ["Total", inv.total_profiles], ["Approved", inv.approved_profiles], ["Pending", inv.pending_profiles],
                    ["Brides", inv.brides], ["Grooms", inv.grooms], ["Recorded checks", inv.recorded_checks],
                    ["Approved photos", inv.photos], ["Castes", inv.castes_covered], ["Districts", inv.districts_covered],
                  ].map(([label, value]) => (
                    <span key={String(label)} className="rounded-full border border-gold/30 bg-cream px-3 py-1 text-slate-700">
                      {label}: <b>{metric(value)}</b>
                    </span>
                  ))}
                </div>
              </section>
            )}

            {/* ---- channels + top pages ---- */}
            <div className="grid md:grid-cols-2 gap-4">
              <div className="bg-white rounded-2xl border border-gold/25 p-4">
                <div className="font-bold text-maroon text-[14px]">{te ? "📲 Traffic channels (ఎక్కడ నుంచి వచ్చారు)" : "📲 Traffic channels (where from)"}</div>
                <div className="mt-3 space-y-2">
                  {Object.entries(stats.by_channel || {}).map(([k, v]) => {
                    const max = Math.max(...Object.values(stats.by_channel as Record<string, number>).map(Number), 1);
                    return (
                      <div key={k}>
                        <div className="flex justify-between text-[11px]"><span className="font-bold">{te ? k : apiDisplayMessage({ message_en: k }, false, "Other")}</span><span>{String(v)}</span></div>
                        <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                          <div className="h-2 gold-gradient" style={{ width: `${(Number(v) / max) * 100}%` }} />
                        </div>
                      </div>
                    );
                  })}
                  {!Object.keys(stats.by_channel || {}).length && <div className="text-[12px] text-gray-500">{te ? "ఇంకా traffic లేదు — channels post చెయ్యండి" : "No traffic yet — post to channels"}</div>}
                </div>
              </div>
              <div className="bg-white rounded-2xl border border-gold/25 p-4">
                <div className="font-bold text-maroon text-[14px]">{te ? "🔥 Top pages (ఎక్కడ ఎక్కువ చూస్తున్నారు)" : "🔥 Top pages (most viewed)"}</div>
                <div className="mt-3 space-y-1.5">
                  {(stats.top_paths || []).map((p: any) => (
                    <div key={p.path} className="flex justify-between text-[12px] bg-cream rounded-xl px-3 py-2">
                      <span className="truncate">{p.path}</span><span className="font-bold text-maroon">{p.visits}</span>
                    </div>
                  ))}
                  {!(stats.top_paths || []).length && <div className="text-[12px] text-gray-500">{te ? "ఇంకా data లేదు" : "No data yet"}</div>}
                </div>
              </div>
            </div>

            {/* ---- leads table ---- */}
            <div className="bg-white rounded-2xl border border-gold/25 p-4">
              <div className="flex items-center justify-between">
                <div className="font-bold text-maroon text-[14px]">{te ? "📱 Leads (number ఇచ్చిన వాళ్లు) — follow-up చెయ్యండి" : "📱 Leads (gave numbers) — follow up"}</div>
                <div className="text-[11px] text-gray-500">{leads.length} shown</div>
              </div>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-[12px]">
                  <thead>
                    <tr className="text-left text-gray-500">
                      <th className="py-1">{te ? "లీడ్" : "Lead"}</th><th>{te ? "నంబర్" : "Number"}</th><th>{te ? "లింగం" : "Gender"}</th><th>{te ? "జిల్లా" : "District"}</th>
                      <th>{te ? "మూలం" : "Source"}</th><th>{te ? "స్టేటస్" : "Status"}</th><th>{te ? "సంప్రదింపు అక్సెప్ట్" : "Contact consent"}</th><th>{te ? "Follow-up" : "Follow-up"}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {leads.map((l) => (
                      <tr key={l.id} className="border-t border-gold/15">
                        <td className="py-1.5 font-mono text-[11px]">{l.id}</td>
                        <td className="font-bold">{l.phone}</td>
                        <td>{te ? (l.gender || "—") : apiDisplayMessage({ message_en: l.gender }, false, "—")}</td>
                        <td>{te ? (l.district || "—") : apiDisplayMessage({ message_en: l.district }, false, "—")}</td>
                        <td>{te ? (l.source || "—") : apiDisplayMessage({ message_en: l.source }, false, "Other")}</td>
                        <td>
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${l.status === "converted" ? "bg-emerald-100 text-emerald-800" :
                            l.status === "contacted" ? "bg-amber-100 text-amber-800" : "bg-gray-100 text-gray-700"}`}>
                            {te ? (l.status || "—") : apiDisplayMessage({ message_en: l.status }, false, "Unknown")}
                          </span>
                        </td>
                        <td>{l.contact_consent ? (te ? "అవును — registration హెల్ప్ మాత్రమే" : "Yes — registration help only") : (te ? "లేదు" : "No")}</td>
                        <td>
                          {l.contact_consent && !l.followup_queued_at ? (
                            <button type="button" onClick={() => followup(l.id)} disabled={busy === l.id}
                              className="px-3 py-1.5 rounded-full maroon-gradient text-white font-bold text-[10px] disabled:opacity-50">
                              {busy === l.id ? "…" : te ? "📲 Opt-in follow-up" : "📲 Opt-in follow-up"}
                            </button>
                          ) : l.followup_queued_at ? (
                            <span className="text-[10px] text-amber-800">{te ? "క్యూలో ఉంది; చేరిందని నిర్ధారణ లేదు" : "Queued; delivery not confirmed"}</span>
                          ) : (
                            <span className="text-[10px] text-slate-500">{te ? "సంప్రదింపు consent లేదు" : "No contact opt-in"}</span>
                          )}
                        </td>
                      </tr>
                    ))}
                    {!leads.length && <tr><td colSpan={8} className="py-3 text-gray-500">{te ? "ఇంకా leads లేవు — హెల్ప్ కోసం స్వచ్ఛందంగా contact consent ఇచ్చినప్పుడు మాత్రమే follow-up చేయండి." : "No leads yet — follow up only when a person has explicitly opted in to registration help."}</td></tr>}
                  </tbody>
                </table>
              </div>
            </div>

            {/* ---- WhatsApp queue controls ---- */}
            <div className="bg-white rounded-2xl border border-gold/25 p-4">
              <div className="font-bold text-maroon text-[14px]">{te ? "🛡️ WhatsApp queue & sending controls" : "🛡️ WhatsApp queue & sending controls"}</div>
              <div className="mt-3 grid grid-cols-2 md:grid-cols-5 gap-3 text-[12px]">
                <div className="bg-cream rounded-xl px-3 py-2">mode: <b>{wa?.whatsapp_mode}</b></div>
                <div className="bg-cream rounded-xl px-3 py-2">gap: <b>{ab.random_gap || "—"}</b></div>
                <div className="bg-cream rounded-xl px-3 py-2">queue: <b>{wa?.queued}</b> (interest {wa?.queued_interest})</div>
                <div className="bg-cream rounded-xl px-3 py-2">cap today: <b>{ab.warmup_cap_today ?? "—"}</b> / {ab.daily_cap ?? "—"}</div>
                <div className="bg-cream rounded-xl px-3 py-2">hours: <b>{(ab.active_hours_ist || []).join("–")} IST</b></div>
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <button type="button" onClick={() => waAction("/api/wa/pause")} className="px-4 py-2 rounded-full border border-rose-300 text-rose-700 font-bold text-[12px]">⏸️ Pause WhatsApp</button>
                <button type="button" onClick={() => waAction("/api/wa/resume")} className="px-4 py-2 rounded-full border border-emerald-300 text-emerald-700 font-bold text-[12px]">▶️ Resume</button>
                <button type="button" onClick={() => waAction("/api/wa/reset_day")} className="px-4 py-2 rounded-full border border-gold/40 text-maroon font-bold text-[12px]">🔄 Reset day counter</button>
              </div>
              <div className="mt-2 text-[11px] text-gray-500">
                {te
                  ? "సెట్ చేసిన ఆలస్యం, సమయ పరిమితులు పంపడాన్ని నియంత్రిస్తాయి మాత్రమే; ఇవి ప్లాట్‌ఫారమ్ నిబంధనలను దాటవేయవు, సందేశం చేరుతుందని హామీ ఇవ్వవు."
                  : "Configured delays and time windows are sending controls only; they do not prevent platform restrictions or guarantee delivery."}
              </div>
            </div>

            {/* ---- lead sources ---- */}
            <div className="grid md:grid-cols-2 gap-4">
              <div className="bg-white rounded-2xl border border-gold/25 p-4">
                <div className="font-bold text-maroon text-[14px]">📍 Leads by district</div>
                <div className="mt-2 space-y-1">
                  {Object.entries(stats.leads_by_district || {}).map(([k, v]) => {
                    const label = te ? k : apiDisplayMessage({ message_en: k }, false, "Other");
                    return <div key={k} className="flex justify-between text-[12px]"><span>{label}</span><b className="text-maroon">{String(v)}</b></div>;
                  })}
                  {!Object.keys(stats.leads_by_district || {}).length && <div className="text-[12px] text-gray-500">{te ? "Data లేదు" : "No data"}</div>}
                </div>
              </div>
              <div className="bg-white rounded-2xl border border-gold/25 p-4">
                <div className="font-bold text-maroon text-[14px]">🧲 Leads by source</div>
                <div className="mt-2 space-y-1">
                  {Object.entries(stats.leads_by_source || {}).map(([k, v]) => {
                    const label = te ? k : apiDisplayMessage({ message_en: k }, false, "Other");
                    return <div key={k} className="flex justify-between text-[12px]"><span>{label}</span><b className="text-maroon">{String(v)}</b></div>;
                  })}
                  {!Object.keys(stats.leads_by_source || {}).length && <div className="text-[12px] text-gray-500">{te ? "Data లేదు" : "No data"}</div>}
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
