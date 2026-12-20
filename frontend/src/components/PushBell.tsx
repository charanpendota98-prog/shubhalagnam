"use client";
/**
 * 🔔 PUSH CONTROL — this device, and what we may send it.
 *
 * The switch has two halves and both must be honest:
 *   • the browser's own state (permission, whether this device holds a push
 *     subscription), which only the browser can answer;
 *   • the member's categories (activity / match digest / security), which live on
 *     the account and are read by the backend event layer.
 *
 * Delivery needs VAPID keys on the server. Until they exist this control says so
 * plainly instead of offering a button that cannot work, and it never claims a
 * notification was delivered: the server reports a send attempt, not a receipt.
 */
import { useCallback, useEffect, useState } from "react";
import StatusText from "@/components/StatusText";
import { Bell, BellOff, Info, ShieldCheck, Smartphone, TriangleAlert } from "lucide-react";
import { apiDisplayMessage, apiGet, apiPost } from "@/lib/api";
import { useLang } from "@/lib/lang";

type Category = "activity" | "match" | "security";
type Prefs = Record<Category, boolean>;

function b64ToU8(base64: string): Uint8Array<ArrayBuffer> {
  const pad = "=".repeat((4 - (base64.length % 4)) % 4);
  const bin = window.atob((base64 + pad).replace(/-/g, "+").replace(/_/g, "/"));
  const out: Uint8Array<ArrayBuffer> = new Uint8Array(new ArrayBuffer(bin.length));
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function bufToB64(buf: ArrayBuffer | null): string {
  if (!buf) return "";
  const bytes = new Uint8Array(buf);
  let bin = "";
  bytes.forEach((b) => { bin += String.fromCharCode(b); });
  return window.btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

const LABELS: Record<Category, { te: string; en: string; noteTe: string; noteEn: string }> = {
  activity: {
    te: "Requests మరియు replies",
    en: "Requests and replies",
    noteTe: "మీకు interest request వచ్చినప్పుడు, లేదా మీ request ఆమోదించబడినప్పుడు ఒకసారి తెలియజేస్తాం.",
    noteEn: "We tell you once when a request arrives, or when your request is accepted.",
  },
  match: {
    te: "రోజువారీ match సూచనలు",
    en: "Daily match suggestions",
    noteTe: "రోజుకు ఒకసారి మాత్రమే, కొత్త profiles ఉన్నప్పుడే. డిఫాల్ట్‌గా ఆఫ్.",
    noteEn: "At most once a day, and only when there is something new. Off by default.",
  },
  security: {
    te: "భద్రత మరియు account",
    en: "Security and account",
    noteTe: "పాస్‌వర్డ్ మార్పు, ప్రొఫైల్ ఆమోదం వంటివి. ఇవి ఎప్పుడూ మీ account గురించే, ఎవరి గురించీ కాదు.",
    noteEn: "Password changes and profile approval. These are about your account only, never about another member.",
  },
};

export default function PushBell({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [supported, setSupported] = useState(true);
  const [vapid, setVapid] = useState("");
  const [mode, setMode] = useState("preview");
  const [perm, setPerm] = useState("");
  const [on, setOn] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [prefs, setPrefs] = useState<Prefs | null>(null);
  const [prefsFailed, setPrefsFailed] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const reg = await navigator.serviceWorker?.ready;
      const sub = await reg?.pushManager?.getSubscription();
      setOn(!!sub);
    } catch { /* a browser that cannot answer is treated as "off" */ }
    try { setPerm(Notification.permission); } catch { /* ignore */ }
  }, []);

  const loadPrefs = useCallback(async () => {
    setPrefsFailed(false);
    const { ok, data } = await apiGet<{ prefs?: Prefs }>(`/api/push/prefs/${encodeURIComponent(myId)}`);
    if (ok && data?.prefs) setPrefs(data.prefs);
    else setPrefsFailed(true);
  }, [myId]);

  useEffect(() => {
    const ok = typeof window !== "undefined" && "Notification" in window
      && "serviceWorker" in navigator && "PushManager" in window;
    setSupported(ok);
    if (!ok) return;
    void apiGet<{ vapid_public_key?: string; mode?: string }>("/api/push/vapid").then(({ data }) => {
      if (data?.vapid_public_key) { setVapid(data.vapid_public_key); setMode(data.mode || "live-ready"); }
      else setMode("preview");
    });
    void refresh();
    void loadPrefs();
  }, [refresh, loadPrefs]);

  const enable = async () => {
    setBusy(true); setMsg("");
    try {
      const p = await Notification.requestPermission();
      setPerm(p);
      if (p !== "granted") {
        setMsg(te ? "🔕 అనుమతి ఇవ్వలేదు — బ్రౌజర్ సెట్టింగ్‌లలో ఈ సైట్‌కు notifications అనుమతించండి." : "🔕 Permission was not given. Allow notifications for this site in your browser settings.");
        setBusy(false); return;
      }
      if (!vapid) {
        setMsg(te ? "ℹ️ ఈ పరికరంలో అలర్ట్‌లు ఇంకా ఆన్ చేయలేము. మీ requests, matches ఇప్పటిలాగే సైట్‌లో కనిపిస్తాయి." : "ℹ️ Alerts cannot be turned on yet on this device. Your requests and matches still appear on the site as usual.");
        setBusy(false); return;
      }
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToU8(vapid) });
      const { ok, data, errorTelugu } = await apiPost<{ message_telugu?: string; message_en?: string }>("/api/push/subscribe", {
        tsap_id: myId, endpoint: sub.endpoint,
        keys: { p256dh: bufToB64(sub.getKey("p256dh")), auth: bufToB64(sub.getKey("auth")) },
        ua: navigator.userAgent.slice(0, 120),
        lang: te ? "te" : "en",
      });
      setMsg(ok
        ? apiDisplayMessage(data, te, te ? "🔔 ఈ పరికరంలో అలర్ట్‌లు ఆన్ అయ్యాయి." : "🔔 Alerts are on for this device.")
        : apiDisplayMessage(data, te, errorTelugu || (te ? "మళ్లీ ప్రయత్నించండి." : "Please try again.")));
      void refresh();
    } catch {
      setMsg(te ? "అలర్ట్‌లు ఆన్ చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "Could not turn alerts on. Please try again.");
    }
    setBusy(false);
  };

  const disable = async () => {
    setBusy(true); setMsg("");
    try {
      const reg = await navigator.serviceWorker.ready;
      const sub = await reg.pushManager.getSubscription();
      const ep = sub?.endpoint || "";
      if (sub) await sub.unsubscribe();
      const { data } = await apiPost<{ message_telugu?: string; message_en?: string }>("/api/push/unsubscribe", { tsap_id: myId, endpoint: ep });
      setMsg(apiDisplayMessage(data, te, te ? "🔕 ఈ పరికరంలో అలర్ట్‌లు ఆఫ్ అయ్యాయి." : "Alerts are off for this device."));
      void refresh();
    } catch {
      setMsg(te ? "అలర్ట్‌లను ఆపలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "Could not turn alerts off. Please try again.");
    }
    setBusy(false);
  };

  const setCategory = async (key: Category, next: boolean) => {
    setBusy(true); setMsg("");
    const previous = prefs;
    setPrefs((current) => (current ? { ...current, [key]: next } : current));
    const { ok, data } = await apiPost<{ prefs?: Prefs; message_en?: string }>(`/api/push/prefs/${encodeURIComponent(myId)}`, { [key]: next });
    if (ok && data?.prefs) {
      setPrefs(data.prefs);
      setMsg(te ? "సేవ్ అయింది." : "Saved.");
    } else {
      setPrefs(previous);
      setMsg(te ? "సేవ్ అవ్వలేదు. మళ్లీ ప్రయత్నించండి." : "Not saved. Please try again.");
    }
    setBusy(false);
  };

  const test = async () => {
    setBusy(true); setMsg("");
    const { ok, data, errorTelugu } = await apiPost<Record<string, unknown>>(`/api/push/notify/${encodeURIComponent(myId)}`, {
      title: te ? "💍 మన వివాహ — పరీక్షా సందేశం" : "💍 Mana Vivaha — test notification",
      body: te ? "సందేశాలు పనిచేస్తున్నాయి. కొత్త request వచ్చినప్పుడు ఇలాగే కనిపిస్తుంది." : "Notifications are working. A new request will look like this.",
      url: "/me",
    });
    setBusy(false);
    setMsg(ok
      ? apiDisplayMessage(data, te, te ? "పంపడానికి ప్రయత్నించాం. డెలివరీ నిర్ధారణ కాదు." : "A send was attempted. Delivery is not confirmed.")
      : apiDisplayMessage(data, te, errorTelugu || (te ? "పంపలేకపోయాం." : "The test could not be sent.")));
  };

  if (!supported) {
    return (
      <p className="text-[13px] text-slate-500">
        {te
          ? "ℹ️ ఈ బ్రౌజర్‌లో push అలర్ట్‌లు పనిచేయవు (Chrome, Android బాగా పనిచేస్తాయి; iPhone అయితే సైట్‌ను home screen లో చేర్చాలి). మీ requests, matches సైట్‌లో ఎప్పటిలాగే కనిపిస్తాయి."
          : "ℹ️ Push alerts do not work in this browser (Chrome on Android works best; on iPhone the site must be added to the home screen). Your requests and matches still appear on the site as usual."}
      </p>
    );
  }

  return (
    <div data-testid="push-control">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded-full px-3 py-1 text-[12px] font-bold ${on ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`}>
          {on
            ? <><Bell aria-hidden="true" className="mr-1 inline h-3 w-3" />{te ? "ఈ పరికరంలో ఆన్" : "On for this device"}</>
            : <><BellOff aria-hidden="true" className="mr-1 inline h-3 w-3" />{te ? "ఈ పరికరంలో ఆఫ్" : "Off for this device"}</>}
        </span>
        {mode === "preview" && (
          <span className="text-[11px] text-amber-700">
            <Info aria-hidden="true" className="mr-1 inline h-3 w-3" />
            {te ? "అలర్ట్‌లు ఇంకా అందుబాటులోకి రాలేదు" : "alerts are not available yet"}
          </span>
        )}
        {perm === "denied" && (
          <span className="text-[11px] text-red-700">
            <TriangleAlert aria-hidden="true" className="mr-1 inline h-3 w-3" />
            {te ? "బ్రౌజర్ అనుమతి ఆఫ్ ఉంది" : "browser permission is blocked"}
          </span>
        )}
      </div>

      {!on ? (
        <button type="button" onClick={() => void enable()} disabled={busy || !vapid}
          className="mt-3 rounded-xl bg-[#7A0C2E] px-4 py-2 text-[12px] font-bold text-white disabled:opacity-50">
          {busy ? "…" : <><Bell aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "ఈ పరికరంలో అలర్ట్‌లు ఆన్ చేయండి" : "Turn alerts on for this device"}</>}
        </button>
      ) : (
        <div className="mt-3 space-y-2">
          {prefsFailed && (
            <p className="text-[11px] text-amber-900">
              {te ? "మీ అలర్ట్ సెట్టింగ్‌లు చదవలేకపోయాం." : "We could not read your alert settings."}{" "}
              <button type="button" onClick={() => void loadPrefs()} className="font-bold underline">{te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}</button>
            </p>
          )}
          {prefs && (Object.keys(LABELS) as Category[]).map((key) => (
            <label key={key} className="flex cursor-pointer items-start gap-3 rounded-xl bg-slate-50 p-2.5">
              <input type="checkbox" checked={prefs[key]} disabled={busy}
                onChange={(event) => void setCategory(key, event.target.checked)}
                className="mt-0.5 h-4 w-4 shrink-0 accent-[#7A0C2E]" />
              <span className="text-[12px] text-slate-700">
                <span className="font-bold">{te ? LABELS[key].te : LABELS[key].en}</span>
                <span className="mt-0.5 block text-[11px] text-slate-500">{te ? LABELS[key].noteTe : LABELS[key].noteEn}</span>
              </span>
            </label>
          ))}
          <div className="flex flex-wrap gap-2 pt-1">
            <button type="button" onClick={() => void test()} disabled={busy}
              className="rounded-xl bg-green-600 px-4 py-2 text-[12px] font-bold text-white disabled:opacity-50">
              {busy ? "…" : <><Smartphone aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "పరీక్షా సందేశం" : "Test notification"}</>}
            </button>
            <button type="button" onClick={() => void disable()} disabled={busy}
              className="rounded-xl border border-slate-300 px-4 py-2 text-[12px] font-bold text-slate-600 disabled:opacity-50">
              <BellOff aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "ఈ పరికరంలో ఆఫ్ చేయండి" : "Turn off on this device"}
            </button>
          </div>
        </div>
      )}

      {msg && <p className="mt-2 rounded-xl bg-slate-50 p-2 text-[12px] font-bold text-slate-700"><StatusText text={msg} /></p>}

      <p className="mt-2 text-[11px] text-slate-500">
        <ShieldCheck aria-hidden="true" className="mr-1 inline h-3 w-3" />
        {te
          ? "అలర్ట్‌లు ఆఫ్ ఉన్నా మీ requests, matches, భద్రతా సమాచారం సైట్‌లో కనిపిస్తాయి. సందేశంలో ఎవరి పేరు, ఫోన్ నంబర్ ఉండదు — వివరాలు తెరిచాక మాత్రమే."
          : "With alerts off, your requests, matches and security messages still appear on the site. A notification never carries another member's name or phone number; those details appear only after you open the app."}
      </p>
    </div>
  );
}
