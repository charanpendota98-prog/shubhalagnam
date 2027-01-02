"use client";
import "@/components/trust-workspace.css";

import { useCallback, useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { apiDisplayMessage } from "@/lib/api";
import { POLICY_SUPPORT_EMAIL, SUPPORT_ROUTE } from "@/lib/policy-facts";

/**
 * Public status page.
 *
 * The API answers in internal machine states ("manual_or_sandbox_only",
 * "operational (0 indexed public profiles)"). This page is read by members and
 * families, so every state is translated to plain words here and an unrecognised
 * state is shown as "Unknown" rather than printed raw: a new backend value must
 * never reach the public as an enum. Internal operations material (drill notes,
 * phase numbers, operator instructions) is not shown at all.
 */

const STATE_LABELS: Record<string, { en: string; te: string }> = {
  operational: { en: "Working", te: "పని చేస్తోంది" },
  degraded: { en: "Slower than usual", te: "సాధారణం కంటే నెమ్మది" },
  reconciling: { en: "Checking", te: "చెక్ చేస్తోంది" },
  configured: { en: "Connected", te: "కనెక్ట్ అయింది" },
  live_configured: { en: "Connected", te: "కనెక్ట్ అయింది" },
  off: { en: "Off", te: "ఆఫ్" },
  not_configured_optional: { en: "Not set up (optional)", te: "సెట్ చేయలేదు (ఐచ్ఛికం)" },
  manual_or_sandbox_only: { en: "Not connected", te: "కనెక్ట్ కాలేదు" },
  not_configured_queue_only: { en: "Not connected", te: "కనెక్ట్ కాలేదు" },
  disabled_by_kill_switch: { en: "Off", te: "ఆఫ్" },
  advisory_human_only: { en: "Human review only", te: "మనిషి రివ్యూ మాత్రమే" },
  unknown: { en: "Unknown", te: "తెలియదు" },
};

function stateKey(raw: unknown): string {
  return String(raw ?? "").split("(")[0].trim().toLowerCase();
}

function stateLabel(raw: unknown, te: boolean): string {
  const hit = STATE_LABELS[stateKey(raw)] || STATE_LABELS.unknown;
  return te ? hit.te : hit.en;
}

/** "operational (3 indexed public profiles)" -> 3, or null when the count is absent. */
function indexedCount(raw: unknown): number | null {
  const m = /\((\d+)\s+indexed public profiles?\)/i.exec(String(raw ?? ""));
  return m ? Number(m[1]) : null;
}

/** The API sends UTC ISO; a public page shows the reader's clock with its zone named. */
function formatCheckedAt(raw: unknown, te: boolean): string {
  const value = String(raw ?? "").trim();
  if (!value) return "";
  const when = new Date(value);
  if (Number.isNaN(when.getTime())) return "";
  try {
    return (
      new Intl.DateTimeFormat(te ? "te-IN" : "en-IN", {
        timeZone: "Asia/Kolkata",
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: true,
      }).format(when) + " IST"
    );
  } catch {
    return "";
  }
}

export default function StatusPageClient() {
  const { lang } = useLang();
  const te = lang === "te";
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setErr("");
    try {
      const res = await fetch("/api/status", { cache: "no-store" });
      const json = await res.json();
      if (!res.ok) throw new Error(apiDisplayMessage(json, te, "Unable to load live status."));
      setData(json);
    } catch (e: any) {
      setData(null);
      setErr(e?.message || "Unable to load live status.");
    } finally {
      setLoading(false);
    }
  }, [te]);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  const slo = data?.slo || {};
  const providers = data?.providers_honest_state || {};
  const unavailable = te ? "సమాచారం లేదు" : "Unavailable";
  const hasSamples = typeof slo.sample_size === "number" && slo.sample_size > 0;
  const measuredAvailability = hasSamples && typeof slo.observed_availability_pct === "number";
  const indexed = indexedCount(data?.components?.search_v2_projection);
  const checkedAt = formatCheckedAt(data?.checked_at, te);

  const providerRows = [
    { key: "online_payment_gateway", labelEn: "Online payments", labelTe: "ఆన్‌లైన్ చెల్లింపులు", val: providers.online_payment_gateway },
    { key: "sms_otp", labelEn: "SMS codes", labelTe: "SMS కోడ్‌లు", val: providers.sms_otp },
    { key: "transactional_email", labelEn: "Email codes and password reset", labelTe: "ఇమెయిల్ కోడ్‌లు, పాస్‌వర్డ్ రీసెట్", val: providers.transactional_email },
    { key: "whatsapp_bridge", labelEn: "WhatsApp notifications", labelTe: "వాట్సాప్ నోటిఫికేషన్లు", val: providers.whatsapp_bridge },
  ];

  return (
    <div className="mv-trust-workspace max-w-5xl mx-auto px-4 py-8 space-y-6">
      <header className="rounded-3xl border border-amber-200/80 bg-gradient-to-br from-[#5c1224] via-[#4a1020] to-[#2c0913] text-white p-6 md:p-8 shadow-lg">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-widest text-amber-200 font-semibold">
              {te ? "ప్రత్యక్ష సిస్టమ్ స్టేటస్" : "Live system status"}
            </p>
            <h1 className="text-2xl md:text-3xl font-bold mt-1 telugu">
              {te ? "మన వివాహ సిస్టమ్ స్టేటస్" : "Mana Vivaha system status"}
            </h1>
            <p className="text-sm text-amber-100/90 mt-2 max-w-2xl telugu">
              {te
                ? "ఈ పేజీ ఇప్పుడు చెక్ చేసినది మాత్రమే చూపిస్తుంది. ఇది జీవితకాల uptime హామీ కాదు."
                : "This page shows what the site checks right now. It is not a lifetime uptime guarantee."}
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadStatus()}
            disabled={loading}
            className="rounded-xl bg-amber-300 text-[#3c0c19] font-semibold px-4 py-2.5 text-sm hover:bg-amber-200 transition disabled:opacity-60"
          >
            {loading ? (te ? "తాజాకరిస్తోంది..." : "Refreshing...") : te ? "ఇప్పుడే చెక్ చేయండి" : "Refresh Live Check"}
          </button>
        </div>
      </header>

      {err && (
        <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 text-red-900 p-4 text-sm space-y-2">
          <p>{err}</p>
          <button type="button" onClick={() => void loadStatus()} className="rounded-xl border border-red-300 bg-white px-4 py-2 font-semibold">
            {te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}
          </button>
        </div>
      )}

      <p role="status" className="text-sm text-stone-600">
        {te
          ? "ఇది ఇప్పుడు సేకరించిన రిక్వెస్ట్ నమూనా మాత్రమే; మొత్తం కాలం సైట్ పనిచేసిందా లేదా సందేశం చేరిందా అనే హామీ కాదు."
          : "This is a rolling sample of observed requests, not lifetime uptime or a message-delivery guarantee."}
        {checkedAt ? <> {te ? "చెక్ సమయం:" : "Checked:"} <time dateTime={String(data?.checked_at)}>{checkedAt}</time></> : null}
      </p>

      <section className="grid grid-cols-1 md:grid-cols-3 gap-4" aria-label={te ? "ప్రధాన కొలమానాలు" : "Core status measures"}>
        <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase tracking-wide text-stone-500">
            {te ? "మొత్తం స్టేటస్" : "Overall status"}
          </div>
          <div className="mt-2 flex items-center gap-2">
            <span
              className={`inline-block w-3 h-3 rounded-full ${
                data?.overall_status === "operational" ? "bg-emerald-500" : "bg-amber-500"
              }`}
            />
            <span className="text-xl font-bold text-stone-900">
              {loading && !data ? "…" : stateLabel(data?.overall_status, te)}
            </span>
          </div>
          <p className="text-xs text-stone-600 mt-2">
            {te ? "డేటా సమన్వయ చెక్:" : "Data consistency check:"}{" "}
            <strong>{loading && !data ? "…" : stateLabel(data?.components?.transactional_sql_plane, te)}</strong>
          </p>
        </div>

        <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase tracking-wide text-stone-500">
            {te ? "సాధారణంగా పనిచేసిన రిక్వెస్ట్లు (లక్ష్యం 99.5%)" : "Requests answered normally (target 99.5%)"}
          </div>
          <div data-testid="status-availability" className="mt-2 text-2xl font-bold text-stone-900">
            {loading && !data
              ? "…"
              : measuredAvailability
                ? `${slo.observed_availability_pct}%`
                : slo.sample_size === 0
                  ? te
                    ? "నమూనా లేదు"
                    : "No samples yet"
                  : unavailable}
          </div>
          <p className="text-xs text-stone-600 mt-2">
            {loading && !data
              ? "…"
              : measuredAvailability
              ? te
                ? `ఈ సర్వర్ చూసిన చివరి ${slo.sample_size} రిక్వెస్ట్లలో • p95 ${typeof slo.p95_latency_ms === "number" ? `${slo.p95_latency_ms} ms` : "—"}`
                : `Across the last ${slo.sample_size} requests this server has handled • p95 ${typeof slo.p95_latency_ms === "number" ? `${slo.p95_latency_ms} ms` : "—"}`
              : slo.sample_size === 0
                ? te
                  ? "ఇంకా రిక్వెస్ట్ నమూనాలు నమోదు కాలేదు."
                  : "No requests have been recorded yet."
                : te
                  ? "ఈ క్షణం లభ్యత సంఖ్య అందుబాటులో లేదు."
                  : "No availability figure is available from this check."}
          </p>
        </div>

        <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase tracking-wide text-stone-500">
            {te ? "ప్రొఫైల్ వెతుకుడు ఇండెక్స్" : "Profile search index"}
          </div>
          <div data-testid="status-search" className="mt-2 text-base font-bold text-stone-900">
            {loading && !data ? "…" : data?.components?.search_v2_projection ? stateLabel(data.components.search_v2_projection, te) : unavailable}
          </div>
          <p className="text-xs text-stone-600 mt-2">
            {indexed === null
              ? te
                ? "ప్రస్తుత చెక్ ఇచ్చిన వెతుకుడు ఇండెక్స్ స్టేటస్"
                : "Search index state returned by the current check"
              : indexed > 0
                ? te
                  ? `${indexed} పబ్లిక్ ప్రొఫైళ్లు ఇండెక్స్‌లో ఉన్నాయి`
                  : `${indexed} public profiles in the index`
                : te
                  ? "ఇంకా ఏ పబ్లిక్ ప్రొఫైల్ కూడా ఇండెక్స్ కాలేదు"
                  : "No public profiles are indexed yet"}
          </p>
        </div>
      </section>

      <section className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm space-y-4">
        <h2 className="text-lg font-bold text-stone-900 telugu">
          {te ? "చెల్లింపులు, సందేశాలు, నోటిఫికేషన్లు" : "Payments, messages and notifications"}
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
          {providerRows.map((item) => (
            <div key={item.key} className="flex items-center justify-between rounded-xl border border-stone-200 p-3.5">
              <span className="font-medium text-stone-800 telugu">{te ? item.labelTe : item.labelEn}</span>
              <span
                className={`text-xs font-semibold px-2.5 py-1 rounded-full ${
                  ["live_configured", "configured"].includes(stateKey(item.val))
                    ? "bg-emerald-100 text-emerald-900"
                    : "bg-stone-100 text-stone-700"
                }`}
              >
                {item.val ? stateLabel(item.val, te) : loading ? (te ? "చెక్ చేస్తోంది…" : "checking…") : unavailable}
              </span>
            </div>
          ))}
        </div>
        <p className="text-xs text-stone-600 leading-relaxed telugu">
          {te
            ? "ఏదైనా సేవ \"కనెక్ట్ కాలేదు\" అని ఉంటే, ఆ సౌకర్యం ఇంకా అందుబాటులో లేదు అని అర్థం — బయటికి పంపినట్టు నటించము."
            : "\"Not connected\" means the site does not offer that facility yet — nothing is simulated as if it had been sent."}
        </p>
      </section>

      <section className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm space-y-3">
        <h2 className="text-lg font-bold text-stone-900 telugu">{te ? "సహాయం కావాలా?" : "Need help?"}</h2>
        <p className="text-sm text-stone-700 telugu">
          {te
            ? "సైట్ పనిచేయకపోతే, లేదా మీకు ఏదైనా సమస్య ఉంటే — మా సహాయ బృందానికి తెలియజేయండి."
            : "If something on the site is not working for you, tell our support team."}
        </p>
        <div className="flex flex-wrap gap-3 text-sm">
          <Link href="/safety" className="text-[#7a162e] font-semibold underline">
            {te ? "నమ్మకం, భద్రత సెంటర్" : "Trust & Safety Center"}
          </Link>
          <Link href="/privacy" className="text-[#7a162e] font-semibold underline">
            {te ? "గోప్యతా విధానం" : "Privacy Policy"}
          </Link>
          <Link href={SUPPORT_ROUTE} className="text-[#7a162e] font-semibold underline">
            {te ? "సహాయ కేంద్రం" : "Support: Help centre"}
          </Link>
        </div>
      </section>
    </div>
  );
}
