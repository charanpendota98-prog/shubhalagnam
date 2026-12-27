"use client";

/**
 * Saved-search workspace
 * -------------------------
 * One place to manage every saved search: see what is new, open the results,
 * control WhatsApp alerts, and delete searches you no longer need.
 *
 * Rules enforced here (and by the API):
 * • Alerts are opt-in only. Turning them on requires ticking an explicit
 *   consent box in this session; the box is never pre-checked, and the record
 *   of consent is kept server-side (`alert_consent_at`).
 * • "Send now" reports exactly what the server did — queued, skipped because
 *   consent is missing, or skipped because WhatsApp is off. It never claims a
 *   message was delivered.
 * • Counts are described as profiles matching the saved criteria, never as
 *   compatibility, success or outcome signals.
 */

import { savedSearchAlertLine } from "@/lib/channel-status";
import Link from "@/components/LocaleLink";
import "./discovery-workspace.css";
import SceneStage from "@/components/SceneStage";
import { memberScene } from "@/lib/wedding-scenes";
import { useCallback, useEffect, useRef, useState } from "react";
import { apiFetch, apiPost, authHeaders, readApiJson } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { useMemberId } from "@/lib/member-id";
import AuthGate from "@/components/AuthGate";
import { CardSkeletonList } from "@/components/Skeletons";
import ListStatusAnnouncer from "@/components/ListStatusAnnouncer";
import { Button, Card, CardBody, EmptyState } from "@/components/ui";
import { isBroadSavedSearch, summarizeSavedSearch } from "@/lib/saved-search-summary.mjs";

type Row = Record<string, any>;

type SavedSearch = {
  search_id: string;
  name?: string;
  filters?: Row;
  alert?: boolean;
  alert_consent_at?: string;
  new_matches?: number;
  sample?: Row[];
  created_at?: string;
};

const searchObject = (v: unknown): v is Record<string, any> => !!v && typeof v === "object" && !Array.isArray(v);
function validSearchList(data: unknown, owner: string): data is { searches: SavedSearch[] } {
  if (!searchObject(data) || data.success === false || data.tsap_id !== owner || !Array.isArray(data.searches) ||
      !Number.isSafeInteger(data.count) || data.count !== data.searches.length) return false;
  const ids = new Set<string>();
  return data.searches.every((row: unknown) => {
    if (!searchObject(row) || row.tsap_id !== owner || typeof row.search_id !== "string" ||
        !/^[A-Za-z0-9_-]+$/.test(row.search_id) || ids.has(row.search_id) || !searchObject(row.filters)) return false;
    ids.add(row.search_id);
    if (!Object.entries(row.filters).every(([k, v]) => {
      if (v == null) return true;
      if (["verified_only", "photo_only", "nri_only"].includes(k)) return typeof v === "boolean";
      if (["age_min", "age_max", "salary_min", "salary_max"].includes(k)) return typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
      return typeof v === "string";
    })) return false;
    for (const k of ["name", "alert_consent_at", "created_at"]) if (row[k] != null && typeof row[k] !== "string") return false;
    if (typeof row.alert !== "boolean" || !Number.isSafeInteger(row.new_matches) || row.new_matches < 0 || row.new_matches > 5 || !Array.isArray(row.sample) || row.sample.length > 3 || row.sample.length > row.new_matches) return false;
    const sampleIds = new Set<string>();
    return row.sample.every((profile: unknown) => {
      if (!searchObject(profile) || typeof profile.tsap_id !== "string" || !profile.tsap_id || profile.tsap_id === owner || sampleIds.has(profile.tsap_id) || (profile.full_name != null && typeof profile.full_name !== "string")) return false;
      sampleIds.add(profile.tsap_id); return true;
    });
  });
}

type Notice = { tone: "ok" | "error" | "info"; text: string };

type AlertsResult = {
  success?: boolean;
  details?: { search_id: string; new_matches: number; queued: boolean }[];
  alerts_sent?: number;
  alerts_queued?: number;
  alerts_skipped?: number;
  new_matches_total?: number;
  message_en?: string;
  message_telugu?: string;
};

function validAlertsResult(data: unknown, searches: SavedSearch[]): data is AlertsResult {
  if (!searchObject(data) || data.success !== true || !Array.isArray(data.details)) return false;
  for (const key of ["alerts_queued", "alerts_skipped", "new_matches_total"]) if (!Number.isSafeInteger(data[key]) || data[key] < 0) return false;
  const ids = new Set<string>();
  let total = 0, queued = 0;
  for (const row of data.details) {
    if (!searchObject(row) || typeof row.search_id !== "string" || !row.search_id || ids.has(row.search_id) || !searches.some((search) => search.search_id === row.search_id && search.alert === true && Boolean(search.alert_consent_at)) || !Number.isSafeInteger(row.new_matches) || row.new_matches < 1 || row.new_matches > 5 || typeof row.queued !== "boolean") return false;
    ids.add(row.search_id); total += row.new_matches; queued += row.queued ? 1 : 0;
  }
  return data.details.length + data.alerts_skipped <= searches.length && data.new_matches_total === total && data.alerts_queued === queued && (data.alerts_sent == null || data.alerts_sent === queued);
}

function formatDate(value: string | undefined, te: boolean): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  try {
    return date.toLocaleDateString(te ? "te-IN" : "en-IN", { day: "numeric", month: "short", year: "numeric" });
  } catch {
    return String(value).slice(0, 10);
  }
}

function sampleNames(sample: Row[] | undefined): string {
  if (!Array.isArray(sample) || !sample.length) return "";
  return sample
    .map((row) => String(row?.full_name || row?.tsap_id || "").trim())
    .filter(Boolean)
    .slice(0, 3)
    .join(", ");
}

export default function SavedSearchWorkspace({ faith = "" }: { faith?: string }) {
  const { lang } = useLang();
  const te = lang === "te";

  const { id: myId } = useMemberId();
  const [searches, setSearches] = useState<SavedSearch[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [unauthorized, setUnauthorized] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const loadEpoch = useRef(0);
  const actionEpoch = useRef(0);
  useEffect(() => () => { actionEpoch.current++; }, [myId]);

  const [pendingId, setPendingId] = useState("");
  const [sendingId, setSendingId] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState("");
  const [consentFor, setConsentFor] = useState("");
  const [notice, setNotice] = useState<Notice | null>(null);

  const load = useCallback(async () => {
    if (!myId) {
      setLoading(false);
      return;
    }
    const epoch = ++loadEpoch.current;
    setLoading(true);
    setSearches([]);
    setLoadError(false);
    setUnauthorized(false);
    try {
      const response = await fetch(`/api/saved-searches/${encodeURIComponent(myId)}`, { headers: authHeaders() });
      if (epoch !== loadEpoch.current) return;
      if (response.status === 401 || response.status === 403) {
        setUnauthorized(true);
        setSearches([]);
        return;
      }
      if (!response.ok) {
        setLoadError(true);
        return;
      }
      const data = await readApiJson(response);
      if (epoch !== loadEpoch.current) return;
      if (!validSearchList(data, myId)) throw new Error("Saved searches unavailable");
      setSearches(data.searches);
      return data.searches;
    } catch {
      if (epoch === loadEpoch.current) setLoadError(true);
    } finally {
      if (epoch === loadEpoch.current) setLoading(false);
    }
  }, [myId]);

  useEffect(() => {
    void load();
    return () => { loadEpoch.current++; };
  }, [load, attempt]);

  const setAlert = async (search: SavedSearch, enable: boolean) => {
    const id = String(search.search_id || "");
    if (!id) return;
    const epoch = ++actionEpoch.current;
    setPendingId(id);
    setNotice(null);
    const { ok, data } = await apiFetch<{ success?: boolean; search_id?: string; alert_enabled?: boolean }>(
      `/api/saved-searches/${encodeURIComponent(myId)}/${encodeURIComponent(id)}`,
      { method: "PUT", body: { alert: enable, alert_consent_confirmed: true } },
    );
    if (epoch !== actionEpoch.current) return;
    setPendingId("");
    setConsentFor("");
    if (!ok || data?.success !== true || data.search_id !== id || data.alert_enabled !== enable) {
      setNotice({
        tone: "error",
        text: te ? "సజెషన్‌ల మార్పు కన్ఫర్మ్ అవ్వలేదు. మళ్లీ తెరిచి ఎంపికను చూడండి." : "The alert update was not confirmed. Reload and check the setting before trying again.",
      });
      return;
    }
    const current = await load();
    if (epoch !== actionEpoch.current) return;
    const updated = current?.find((row) => row.search_id === id);
    if (!updated || updated.alert !== enable || (enable && !updated.alert_consent_at)) {
      setNotice({ tone: "error", text: te ? "సజెషన్‌ల ఎంపికను కన్ఫర్మ్ చేయలేకపోయాం. మళ్లీ తెరిచి చూడండి." : "We could not confirm the alert setting. Reload and check before trying again." });
      return;
    }
    setNotice({ tone: enable ? "ok" : "info", text: te ? (enable ? "ఈ వెతుకుడుకు సూచనలు ప్రారంభించాం." : "ఈ వెతుకుడుకు సూచనలు ఆపివేశాం.") : (enable ? "Alerts are on for this search." : "Notifications are off for this search.") });
  };

  const sendNow = async (search: SavedSearch) => {
    const id = String(search.search_id || "");
    if (!id) return;
    const epoch = ++actionEpoch.current;
    setSendingId(id);
    setNotice(null);
    const { ok, data } = await apiPost<AlertsResult>(`/api/saved-searches/${encodeURIComponent(myId)}/alerts`, {});
    if (epoch !== actionEpoch.current) return;
    setSendingId("");
    if (!ok || !validAlertsResult(data, searches)) {
      setNotice({
        tone: "error",
        text: te ? "సజెషన్‌ల రిజల్ట్ కన్ఫర్మ్ అవ్వలేదు. మళ్లీ పంపే ముందు వాట్సాప్ చూడండి." : "The alert result could not be confirmed. Check WhatsApp before sending again.",
      });
      return;
    }
    const queued = data!.alerts_queued!;
    const skipped = data!.alerts_skipped!;
    const total = data!.new_matches_total!;
    const text = queued > 0
      ? (te ? `${queued} వెతుకుడు సూచనలు వాట్సాప్ క్యూలో పెట్టాం. చేరినట్లు నిర్ధారణ లేదు.` : `${queued} saved-search alert(s) queued for WhatsApp. Delivery is not confirmed.`)
      : total > 0
      ? (te ? "సరిపోయే ప్రొఫైళ్లు ఉన్నాయి, కానీ సజెషన్‌లు క్యూలో పెట్టలేదు." : "Matching profiles are available, but no alerts were queued.")
      : skipped > 0
      ? (te ? `సూచనలు క్యూలో పెట్టలేదు. ${skipped} వెతుకుడులను దాటవేశాం.` : `No alerts were queued. ${skipped} saved search(es) were skipped.`)
      : (te ? "ఇప్పుడు దాచుకున్న వెతుకుడులకు కొత్త ప్రొఫైళ్లు లేవు." : "There are no new saved-search matches right now.");
    setNotice({ tone: queued > 0 ? "ok" : "info", text });
  };

  const remove = async (search: SavedSearch) => {
    const id = String(search.search_id || "");
    if (!id) return;
    const epoch = ++actionEpoch.current;
    setPendingId(id);
    setNotice(null);
    const { ok, data } = await apiFetch<{ success?: boolean }>(`/api/saved-searches/${encodeURIComponent(myId)}/${encodeURIComponent(id)}`, { method: "DELETE" });
    if (epoch !== actionEpoch.current) return;
    setPendingId("");
    setConfirmDeleteId("");
    if (!ok || data?.success !== true) {
      setNotice({
        tone: "error",
        text: te ? "తొలగింపు కన్ఫర్మ్ అవ్వలేదు. మళ్లీ తెరిచి చూడండి." : "Deletion was not confirmed. Reload and check before trying again.",
      });
      return;
    }
    const current = await load();
    if (epoch !== actionEpoch.current) return;
    if (!current || current.some((row) => row.search_id === id)) {
      setNotice({ tone: "error", text: te ? "తొలగింపు కన్ఫర్మ్ అవ్వలేదు. మళ్లీ తెరిచి చూడండి." : "Deletion could not be confirmed. Reload and check before trying again." });
      return;
    }
    setNotice({ tone: "info", text: te ? "దాచుకున్న వెతుకుడును తొలగించాం." : "Saved search deleted." });
  };

  if (unauthorized || (!loading && !myId)) {
    return <section className="mv-discovery-workspace mx-auto w-full max-w-4xl px-4 py-6 sm:px-6 sm:py-8"><header className="mv-discovery-heading"><h1>{te ? "దాచుకున్న వెతుకుడులు, సజెషన్‌లు" : "Saved searches and alerts"}</h1></header><AuthGate note={te ? "మీరు దాచుకున్న వెతుకుడులు, సజెషన్‌ల ఎంపికలను చూడటానికి లాగిన్ చేయండి." : "Log in to manage your saved searches and alerts."} /></section>;
  }

  return (
    <section className="mv-discovery-workspace mx-auto w-full max-w-4xl px-4 py-6 sm:px-6 sm:py-8" aria-label={te ? "నా వెతుకుడులు" : "My saved searches"}>
      <SceneStage
        /* The member's own community's frame when the server knew it, else this page's neutral
           still. detail-saved is now this page's frame alone: /login went neutral. */
        scene={memberScene(faith, "detail-saved")}
        step="04"
        eyebrow={te ? "మన వివాహ · వెతుకుడులు" : "MANA VIVAHA · SAVED SEARCHES"}
        title={te ? "దాచుకున్న వెతుకుడులు, సజెషన్‌లు" : "Saved searches and alerts"}
        lead={te ? "మీరు దాచుకున్న వెతుకుడులు‌ను తెరవండి. కొత్త ప్రొఫైళ్ల గురించి సజెషన్‌లు కావాలో ఎంచుకోండి." : "Open your saved filters and choose whether to receive alerts."}
      />
      <div className="mb-4 flex justify-end sm:mb-6">
        <Link
          href="/matches"
          className="inline-flex min-h-11 shrink-0 items-center justify-center rounded-full border border-maroon/30 px-4 py-2 text-xs font-bold text-maroon"
        >
          {te ? "కొత్త వెతుకుడు సేవ్ చేయండి" : "Save a new search"}
        </Link>
      </div>

      {/* The list's own live region: mounted before the read starts and kept
          after it ends, so it carries both "loading" and what arrived. The
          notice region below is a different thing — it reports actions on a
          row, and is left alone. The skeleton stays silent (announce={false}). */}
      <ListStatusAnnouncer
        state={unauthorized ? "idle" : loadError ? "error" : loading ? "loading" : "ready"}
        loading={te ? "దాచుకున్న వెతుకుడులు లోడ్ అవుతున్నాయి." : "Loading your saved searches."}
        loaded={
          searches.length === 0
            ? te ? "వెతుకుడులు లోడ్ అయ్యాయి. దాచుకున్న వెతుకుడులు ఇంకా లేవు." : "Saved searches loaded. There are none yet."
            : te ? `వెతుకుడులు లోడ్ అయ్యాయి. ${searches.length} దాచుకున్న వెతుకుడులు ఉన్నాయి.` : `Saved searches loaded. ${searches.length} saved search${searches.length === 1 ? "" : "es"}.`
        }
      />

      {notice && (
        <div
          role={notice.tone === "error" ? "alert" : "status"}
          aria-live={notice.tone === "error" ? "assertive" : "polite"}
          className={`mb-4 rounded-xl border px-3 py-2.5 text-xs font-semibold ${
            notice.tone === "error"
              ? "border-amber-200 bg-amber-50 text-amber-950"
              : notice.tone === "ok"
                ? "border-emerald-200 bg-emerald-50 text-emerald-950"
                : "border-slate-200 bg-slate-50 text-slate-800"
          }`}
        >
          {notice.text}
        </div>
      )}

      {loading ? (
        <CardSkeletonList n={3} announce={false} />
      ) : loadError ? (
        <Card tone="brand" interactive className="mv-card">
          <CardBody>
            <p role="alert" className="text-sm text-amber-950">
              {te ? "దాచుకున్న వెతుకుడులు రాలేదు." : "Your saved searches could not be loaded. This does not mean no searches were saved."}
            </p>
            <div className="mt-3">
              <Button type="button" onClick={() => setAttempt((value) => value + 1)}>
                {te ? "మళ్లీ ప్రయత్నించండి" : "Retry"}
              </Button>
            </div>
          </CardBody>
        </Card>
      ) : searches.length === 0 ? (
        <Card tone="brand" interactive className="mv-card">
          <CardBody>
            <EmptyState
              title={te ? "దాచుకున్న వెతుకుడులు ఇంకా లేవు" : "No saved searches yet"}
              description={
                te
                  ? "మీకు నచ్చిన ఫిల్టర్లతో శోధించి, ఆ వెతుకుడును సేవ్ చేసుకోండి — తర్వాత ఒకే క్లిక్‌లో తిరిగి చూడవచ్చు."
                  : "Search with the filters you care about and save it — then come back to those exact results in one tap."
              }
              action={
                <Link href="/matches" className="ds-btn ds-btn--secondary">
                  {te ? "ప్రొఫైళ్లు చూడండి" : "Browse profiles"}
                </Link>
              }
            />
          </CardBody>
        </Card>
      ) : (
        <div className="space-y-3">
          {searches.map((search) => {
            const id = String(search.search_id || "");
            const alertsOn = search.alert === true && Boolean(search.alert_consent_at);
            const legacyNeedsConsent = search.alert === true && !search.alert_consent_at;
            const count = search.new_matches!;
            const names = sampleNames(search.sample);
            const broad = isBroadSavedSearch(search.filters || {});
            const busy = Boolean(pendingId || sendingId);
            return (
              <Card key={id}>
                <CardBody>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <h2 className="break-words text-sm font-bold text-slate-900 sm:text-base">
                        {String(search.name || (te ? "సేవ్ చేసిన వెతుకుడు" : "Saved search"))}
                      </h2>
                      <p className="mt-1 text-xs leading-relaxed text-slate-600">
                        {summarizeSavedSearch(search.filters || {}, te)}
                      </p>
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
                        <span className="rounded-full bg-slate-100 px-2.5 py-1 font-bold text-slate-800">
                          {alertsOn
                            ? count >= 5
                              ? te
                                ? "5+ కొత్త ప్రొఫైళ్లు"
                                : "5+ new profiles"
                              : te
                                ? `${count} కొత్త ప్రొఫైళ్లు`
                                : `${count} new ${count === 1 ? "profile" : "profiles"}`
                            : count >= 5
                              ? te
                                ? "5+ ప్రొఫైళ్లు సరిపోతున్నాయి"
                                : "5+ profiles match"
                              : te
                                ? `${count} ప్రొఫైళ్లు సరిపోతున్నాయి`
                                : `${count} ${count === 1 ? "profile matches" : "profiles match"}`}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-1 font-bold ${
                            alertsOn ? "bg-amber-100 text-amber-900" : "bg-emerald-100 text-emerald-900"
                          }`}
                        >
                          {alertsOn
                            ? te
                              ? "సజెషన్‌లు ప్రారంభమయ్యాయి"
                              : "Alerts on"
                            : legacyNeedsConsent
                              ? te
                                ? "ఒప్పుకోలు నమోదు చేసే వరకు సజెషన్‌లు నిలిపివేశారు"
                                : "Alerts paused until consent is recorded"
                              : te
                                ? "సజెషన్‌లు ఆపివేశారు"
                                : "Alerts off"}
                        </span>
                        {search.created_at && formatDate(search.created_at, te) && (
                          <span className="text-slate-500">{formatDate(search.created_at, te)}</span>
                        )}
                      </div>
                      {names && (
                        <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
                          {te ? "తాజావి: " : "Latest: "}
                          {names}
                        </p>
                      )}
                      {broad && (
                        <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
                          {te
                            ? "ఈ వెతుకుడులో ఫిల్టర్లు లేవు. దాదాపు అన్ని ప్రొఫైళ్లు సరిపోతాయి."
                            : "This search has no filters, so almost every profile matches it."}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <Link
                      href={`/matches?search=${encodeURIComponent(id)}`}
                      className="inline-flex min-h-11 items-center justify-center rounded-lg bg-indigo-700 px-3 text-xs font-bold text-white"
                    >
                      {te ? "రిజల్ట్స్ చూడండి" : "View results"}
                    </Link>

                    {alertsOn ? (
                      <Button
                        type="button"
                        variant="secondary"
                        loading={pendingId === id}
                        disabled={busy}
                        onClick={() => void setAlert(search, false)}
                      >
                        {te ? "సజెషన్‌లు ఆపండి" : "Turn off alerts"}
                      </Button>
                    ) : consentFor === id ? (
                      <span className="sr-only" />
                    ) : (
                      <Button
                        type="button"
                        variant="secondary"
                        loading={pendingId === id}
                        disabled={busy}
                        onClick={() => setConsentFor(id)}
                      >
                        {legacyNeedsConsent
                          ? te
                            ? "ఒప్పుకోలుని ఎంటర్ చేయండి"
                            : "Record consent"
                          : te
                            ? "సజెషన్‌లు స్టార్ట్ చేయండి"
                            : "Turn on alerts"}
                      </Button>
                    )}

                    <Button
                      type="button"
                      variant="ghost"
                      loading={sendingId === id}
                      disabled={busy}
                      onClick={() => void sendNow(search)}
                    >
                      {te ? "అన్ని వెతుకుడుల సజెషన్‌లు పంపండి" : "Send alerts for all enabled searches"}
                    </Button>

                    {confirmDeleteId === id ? (
                      <Button type="button" variant="outline" loading={pendingId === id} disabled={busy} onClick={() => void remove(search)}>
                        {te ? "తొలగింపు కన్ఫర్మ్ చేయండి" : "Confirm delete"}
                      </Button>
                    ) : (
                      <Button type="button" variant="ghost" disabled={busy} onClick={() => setConfirmDeleteId(id)}>
                        {te ? "తొలగించు" : "Delete"}
                      </Button>
                    )}
                    {confirmDeleteId === id && (
                      <Button type="button" variant="ghost" onClick={() => setConfirmDeleteId("")}>
                        {te ? "రద్దు" : "Cancel"}
                      </Button>
                    )}
                  </div>

                  {consentFor === id && (
                    <div className="mt-3 space-y-2 rounded-xl border border-amber-200 bg-amber-50 p-3">
                      <p className="text-xs leading-relaxed text-amber-950">
                        {te
                          ? "ఈ వెతుకుడుకు సరిపోయే కొత్త ప్రొఫైళ్లు ఉన్నప్పుడు మీకు WhatsApp మెసేజ్ పంపాలని మీరు అడుగుతున్నారు. ఇది మీ ఇష్టం; ఎప్పుడైనా ఆపేయవచ్చు. మెసేజ్‌లో ఫోన్ నంబర్లు ఉండవు."
                          : "You are asking us to send you a WhatsApp message when new profiles match this search. This is optional and you can stop it any time. The message never contains phone numbers."}
                      </p>
                      <label className="flex min-h-11 items-start gap-2 text-xs font-semibold text-amber-950">
                        <input
                          type="checkbox"
                          className="mt-0.5 h-5 w-5 shrink-0 accent-maroon"
                          checked={false}
                          disabled={busy}
                          onChange={(event) => {
                            if (event.target.checked) void setAlert(search, true);
                          }}
                        />
                        <span>
                          {te
                            ? "ఈ వెతుకుడుకు WhatsApp సజెషన్‌లు కావాలని నేను ఒప్పుకుంటున్నాను."
                            : "I want WhatsApp alerts for this saved search. I consent."}
                        </span>
                      </label>
                      <div className="flex flex-wrap gap-2">
                        <Button type="button" variant="ghost" onClick={() => setConsentFor("")}>
                          {te ? "రద్దు" : "Cancel"}
                        </Button>
                      </div>
                    </div>
                  )}

                  {confirmDeleteId === id && (
                    <p className="mt-2 text-[11px] leading-relaxed text-slate-600">
                      {alertsOn
                        ? te
                          ? "ఈ వెతుకుడును తొలగిస్తే దీనికి వచ్చే సజెషన్‌లు కూడా ఆగుతాయి."
                          : "Deleting also stops future alerts for this saved search."
                        : te
                          ? "దాచుకున్న ఈ వెతుకుడు మాత్రమే డిలీట్ అవుతుంది."
                          : "Only this saved search will be deleted."}
                    </p>
                  )}
                </CardBody>
              </Card>
            );
          })}
        </div>
      )}

      <p className="mt-5 text-[11px] leading-relaxed text-slate-500">
        {te
          ? "సంఖ్యలు ఇప్పుడు ఉన్న ప్రొఫైళ్ల ఆధారంగా ఉంటాయి. అవి విజయం లేదా అనుకూలతకు సంకేతం కాదు. " + savedSearchAlertLine(true)
          : "Counts reflect the profiles available right now; they are not a signal of compatibility or outcome. " + savedSearchAlertLine(false)}
      </p>
    </section>
  );
}
