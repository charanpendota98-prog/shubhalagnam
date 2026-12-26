"use client";
import StatusText from "@/components/StatusText";
import { Camera } from "lucide-react";

/**
 * 📸 WAVE 17 — ADMIN photo + selfie moderation queue (Layer-2 human review).
 * Admin key (X-Admin-Key) tho matrame. Wrong-person/group/celebrity → reject + Telugu reason.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Duo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import Link from "@/components/LocaleLink";
import { apiFetch, apiPost, getAdminKey, setAdminKey } from "@/lib/api";
import ProtectedImage from "@/components/ProtectedImage";

type Item = {
  kind: string; revision: string; tsap_id: string; name: string; url: string;
  checks: Record<string, unknown>; at: string;
};

function asRecord(value: unknown): Record<string, unknown> | null {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : null;
}

function text(value: unknown): string {
  if (typeof value === "string") return value.trim();
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  return "";
}

const REJECT_REASONS = [
  { en: "Not your photo (wrong person)", te: "ఇది మీ ఫోటో కాదు — మీ సొంత ఫోటో పంపండి" },
  { en: "Group photo — single photo only", te: "గ్రూప్ ఫోటో వద్దు — మీ single ఫోటో మాత్రమే పంపండి" },
  { en: "Photo of a photo / screenshot", te: "వేరే ఫోటో/screen ని తీసినది — ORIGINAL ఫోటో పంపండి" },
  { en: "Face not clearly visible", te: "ముఖం స్పష్టంగా కనిపించట్లేదు — clear front-face ఫోటో పంపండి" },
  { en: "Celebrity / downloaded image", te: "సినిమా/download ఫోటో వద్దు — మీ original ఫోటో పంపండి" },
];

export default function AdminPhotosPage() {
  const { lang } = useLang();
  const te = lang === "te";
  const [key, setKey] = useState("");
  const [items, setItems] = useState<Item[]>([]);
  const [msg, setMsg] = useState("");
  const [status, setStatus] = useState<"loading" | "ready" | "auth" | "error">("loading");
  const sequence = useRef(0);
  const [busy, setBusy] = useState("");
  const [reasonIdx, setReasonIdx] = useState<Record<string, number>>({});
  const [enlarged, setEnlarged] = useState<Item | null>(null);
  // Portalled to <body> so the site header and tab bar cannot paint over it.
  const [canPortal, setCanPortal] = useState(false);
  // The thumbnail that opened the full-size view, so closing puts the reviewer back there.
  const opener = useRef<HTMLButtonElement | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => { setKey(getAdminKey()); setCanPortal(true); }, []);

  const closeEnlarged = useCallback(() => { setEnlarged(null); }, []);

  // While the full-size view is open the page behind it is inert, Tab cycles inside the
  // dialog, and Escape closes it. Closing hands focus back to the thumbnail that opened it.
  useEffect(() => {
    if (!enlarged) return;
    const dialog = dialogRef.current;
    const behind = Array.from(document.body.children).filter(
      (el) => el !== dialog && !(dialog && el.contains(dialog))
    );
    behind.forEach((el) => el.setAttribute("inert", ""));
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") { setEnlarged(null); return; }
      if (event.key !== "Tab" || !dialog) return;
      const focusable = Array.from(
        dialog.querySelectorAll<HTMLElement>('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])')
      ).filter((el) => !el.hasAttribute("disabled"));
      if (focusable.length === 0) { event.preventDefault(); return; }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (focusable.length === 1 || (!event.shiftKey && document.activeElement === last)) {
        event.preventDefault();
        first.focus();
      } else if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      behind.forEach((el) => el.removeAttribute("inert"));
      opener.current?.focus();
    };
  }, [enlarged]);

  const load = useCallback(async () => {
    const request = ++sequence.current;
    setStatus("loading");
    setMsg("");
    setItems([]);
    const { ok, status: code, data, errorTelugu } = await apiFetch<{ count?: number; queue?: Item[] }>("/api/admin/photos/pending", { admin: true, cache: "no-store" });
    if (request !== sequence.current) return;
    if (!ok) {
      setStatus(code === 401 || code === 403 ? "auth" : "error");
      setMsg(errorTelugu);
      return;
    }
    if (!Array.isArray(data?.queue)) { setStatus("error"); return; }
    setItems(data.queue);
    setStatus("ready");
  }, []);

  // The endpoint already accepts owner/staff cookies. Do not gate its GET on
  // a legacy key or issue a new request for every character typed into a key.
  useEffect(() => { void load(); return () => { sequence.current++; }; }, [load]);

  const review = async (it: Item, decision: "approved" | "rejected") => {
    const chosen = reasonIdx[it.tsap_id + it.kind] ?? -1;
    // A rejection must carry a reason somebody picked. Not because the field would
    // otherwise be empty, but because a defaulted reason is a WRONG reason delivered to
    // the member as an accusation: the first option is "not your photo", and a reviewer
    // who presses Reject without opening the list would tell a real person their own
    // photograph is not of them. Keep the guard here as well as on the button.
    if (decision === "rejected" && chosen < 0) {
      setMsg(te ? "డిక్లైన్ చేయడానికి ముందు కారణం ఎంచుకోండి." : "Choose a reason before rejecting.");
      return;
    }
    setBusy(it.tsap_id + it.kind);
    const r = REJECT_REASONS[chosen] || REJECT_REASONS[0];
    const { ok, status: code, errorTelugu } = await apiPost("/api/admin/photos/review", {
      tsap_id: it.tsap_id, kind: it.kind, revision: it.revision, decision,
      reason: r.en, reason_te: r.te,
    }, true);
    setBusy("");
    if (!ok && code === 409) { await load(); setMsg(te ? "ఫోటో మారింది లేదా ఇప్పటికే రివ్యూ చేశారు. తాజా ఫోటోను చూసి మళ్లీ నిర్ణయించండి." : "The photo changed or was already reviewed. Check the refreshed image before deciding."); return; }
    if (!ok) { setMsg(errorTelugu); if (code === 401 || code === 403) { sequence.current++; setItems([]); setStatus("auth"); } return; }
    setItems((xs) => xs.filter((x) => !(x.tsap_id === it.tsap_id && x.kind === it.kind)));
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <h1 className="flex items-center gap-2 text-2xl font-extrabold text-maroon"><Camera aria-hidden="true" className="h-6 w-6 shrink-0" /><Duo en="Photo Review Queue" te="ఫోటో రివ్యూ" /></h1>
        <Link href="/control" className="inline-flex min-h-10 items-center justify-center rounded-xl border border-maroon/20 px-3 py-2 text-xs font-bold text-maroon hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon focus-visible:ring-offset-2">
          {te ? "← అడ్మిన్ డాష్‌బోర్డ్" : "← Admin dashboard"}
        </Link>
      </div>
      <p className="text-[12px] text-gray-600 telugu">{te ? "Technical checks pass అయిన photos మాత్రమే ఇక్కడ — wrong-person/group/celebrity ని reject చెయ్యండి." : "Only photos that passed technical checks — reject wrong-person/group/celebrity."}</p>

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Link href="/control/login" className="inline-flex min-h-11 items-center rounded-xl border border-maroon/30 px-4 py-2 text-sm font-bold text-maroon">
          {te ? "ఓనర్ / స్టాఫ్ లాగిన్" : "Owner / staff sign in"}
        </Link>
        <button type="button" disabled={status === "loading" || !!busy} onClick={() => void load()} className="min-h-11 shrink-0 whitespace-nowrap rounded-xl border border-slate-300 px-4 py-2 text-sm disabled:opacity-50">
          {status === "loading" ? (te ? "లోడ్ అవుతోంది…" : "Loading…") : (te ? "మళ్లీ లోడ్ చేయండి" : "Refresh queue")}{status === "ready" ? ` (${items.length})` : ""}
        </button>
      </div>
      <details className="mt-3 rounded-xl border border-slate-200 bg-white p-3">
        <summary data-testid="legacy-admin-key-summary" className="cursor-pointer text-sm text-slate-700">{te ? "పాత admin key తో ప్రవేశం" : "Legacy admin key access"}</summary>
        <form className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-end" onSubmit={(e) => { e.preventDefault(); setAdminKey(key); void load(); }}>
          <label className="min-w-0 flex-1 text-xs font-semibold text-slate-700">
            {te ? "అడ్మిన్ కీ" : "Admin key"}
            <input aria-label={te ? "అడ్మిన్ కీ" : "Admin key"} value={key} onChange={(e) => setKey(e.target.value)} type="password" autoComplete="off" className="mt-1 min-h-11 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </label>
          <button type="submit" disabled={status === "loading" || !!busy || !key.trim()} className="min-h-11 shrink-0 whitespace-nowrap rounded-xl bg-maroon px-4 py-2 text-sm font-bold text-white disabled:opacity-50">{te ? "తెరవండి" : "Unlock"}</button>
        </form>
      </details>
      {status === "loading" ? <p role="status" className="mt-4 text-sm text-slate-700">{te ? "ఫోటో రివ్యూ queue లోడ్ అవుతోంది…" : "Loading photo review queue…"}</p> : null}
      {status === "auth" ? <p role="alert" className="mt-4 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">{te ? "లాగిన్ అవసరం లేదా ఈ queue కి అనుమతి లేదు. ఇది ఖాళీ queue అని కాదు. ఓనర్ / స్టాఫ్ ఖాతా‌తో లాగిన్ చేసి మళ్లీ ప్రయత్నించండి." : "Sign-in is required or this account cannot access the queue. This is not an empty queue. Sign in with an authorized owner or staff account and retry."}</p> : null}
      {status === "error" ? <p role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">{te ? "Queue లోడ్ కాలేదు. ఇది ఖాళీ అని కాదు. మళ్లీ లోడ్ చేయండి." : "The queue could not be loaded. This does not mean it is empty. Refresh to retry."} {msg}</p> : null}
      {status === "ready" && msg ? <p role="alert" className="mt-3 text-sm text-maroon">{msg}</p> : null}
      {status === "ready" && items.length === 0 ? (
        <div role="status" className="mt-6 rounded-2xl border border-emerald-200 bg-emerald-50 p-6 text-center font-bold text-emerald-900">
          {te ? "ఇప్పుడు రివ్యూ కోసం ఫోటోలు లేవు." : "No photos currently await review."}
        </div>
      ) : null}

      <div className="mt-4 grid sm:grid-cols-2 gap-3">
        {items.map((it) => {
          const k = it.tsap_id + it.kind;
          const checks = it.checks || {};
          const source = asRecord(checks.photo_source);
          const dup = asRecord(checks.photo_duplicate);
          // A photo carrying a frame hint is here BECAUSE a whole-frame or density measure
          // flagged it and the face check could not settle it.  Naming that reason is the
          // only thing that turns the hint into a decision; without it the reviewer sees a
          // blur number and no reason why this photo is in front of them.
          const frameHint = asRecord(checks.photo_frame_hint);
          const frameReason = text(frameHint?.reason).toUpperCase();
          const frameCheck = frameHint
            ? (frameReason === "SKIPPED"
                ? (te ? "ఒకే ముఖం కనిపించలేదు — ఒక వ్యక్తి నిర్ణయించాలి." : "No single face found - a person must decide.")
                : frameReason === "FACE_TOO_SMALL"
                  ? (te ? "ముఖం నిర్ణయించడానికి చాలా చిన్నది — ఒక వ్యక్తి నిర్ణయించాలి." : "Face too small to judge - a person must decide.")
                  : frameReason === "FACE_CHECK_UNAVAILABLE"
                    ? (te ? "ముఖ తనిఖీ జరగలేదు — ఒక వ్యక్తి నిర్ణయించాలి." : "Face check could not run - a person must decide.")
                    : (te ? `ముఖ ఫలితం: ${frameReason}` : `Face result: ${frameReason}`))
            : (checks.soft_frame || checks.compression_suspect)
              ? (te ? "ముఖం స్పష్టంగా ఉంది (ఫ్రేమ్ మృదువుగా లేదా తక్కువ వివరాలతో ఉంది, ముఖం స్పష్టం)." : "Face judged clear (soft frame or low detail, the face itself is sharp).")
              : (te ? "ఈ ఫోటోకు ఫ్రేమ్ తనిఖీ జరగలేదు." : "Frame check did not run for this photo.");
          const sourceBand = text(source?.band).toLowerCase();
          // CAMERA_EXIF and NO_EXIF are restraint, not findings: printing them would read as suspicion.
          const sourceReasons = Array.isArray(source?.reasons)
            ? (source?.reasons as unknown[])
                .filter((r) => !["CAMERA_EXIF", "NO_EXIF"].includes(text(asRecord(r)?.code).toUpperCase()))
                .map((r) => text(asRecord(r)?.detail))
                .filter(Boolean)
            : [];
          const sourceNote = text(source?.note);
          return (
            <div key={k} className="rounded-2xl border border-gold/30 bg-white p-3 card-shadow">
              <div className="flex flex-col gap-3 sm:flex-row">
                <button type="button" onClick={(event) => { opener.current = event.currentTarget; setEnlarged(it); }}
                  aria-label={te ? "పెద్దది - ఫోటోను పూర్తి సైజులో చూడండి" : "Expand - view photo at full size"}
                  className="relative h-36 w-28 shrink-0 self-start rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon focus-visible:ring-offset-2">
                  <ProtectedImage src={it.url} alt={`${it.kind} review image unavailable`} admin
                    className="w-28 h-36 object-cover rounded-xl border border-slate-200" />
                  <span aria-hidden="true" className="pointer-events-none absolute bottom-1 right-1 rounded bg-black/60 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                    {te ? "పెద్దది" : "Expand"}
                  </span>
                </button>
                <div className="w-full min-w-0 flex-1">
                  <div className="font-bold text-[13px]"><StatusText text={`${it.kind === "selfie" ? "🤳 Selfie" : "📸 Photo"} · ${it.name}`} /></div>
                  <div className="font-mono text-[11px] text-gray-500">{it.tsap_id}</div>
                  <div className="text-[11px] text-gray-600 mt-1">
                    {text(checks.w) || "-"}×{text(checks.h) || "-"} · {text(checks.kb) || "-"}KB · blur {text(checks.blur_score) || "-"} · bright {text(checks.brightness) || "-"}
                  </div>
                  <dl className="mt-1 space-y-0.5 text-[11px] text-gray-600">
                    <div>
                      <dt className="inline font-semibold text-gray-700">{te ? "ఫ్రేమ్ తనిఖీ" : "Frame check"}:{" "}</dt>
                      <dd className="inline">{frameCheck}</dd>
                    </div>
                    <div>
                      <dt className="inline font-semibold text-gray-700">{te ? "మూలం" : "Source"}:{" "}</dt>
                      <dd className="inline">
                        {source ? (
                          sourceBand === "clear" ? (
                            <span>{te ? "స్పష్టం — మూల సంకేతం లేదు; ఇది ఫోన్ ఫోటోకి సాధారణం." : "Clear — no origin signal, which is normal for a phone photo."}</span>
                          ) : sourceBand ? (
                            <>
                              <span className="font-semibold capitalize">{sourceBand}</span>
                              {sourceReasons.length
                                ? <span> · {sourceReasons.join("; ")}</span>
                                : sourceNote ? <span> · {sourceNote}</span> : null}
                            </>
                          ) : (
                            <span>{te ? "మూల ఫలితం ఉంది కానీ band తెలియజేయలేదు." : "An origin result is present but reports no band."}</span>
                          )
                        ) : "photo_source" in checks ? (
                          <span>{te ? "మూల సంకేతం ఏదీ దొరకలేదు." : "No origin signal found for this photo."}</span>
                        ) : (
                          <span>{te ? "ఫోటో మూలం ఇంకా తనిఖీ చేయబడలేదు — ఈ ఫోటోకి ఫలితం నమోదు కాలేదు." : "Photo origin is not checked yet - no result was recorded for this photo."}</span>
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="inline font-semibold text-gray-700">{te ? "ఇదే ఫోటో" : "Duplicate"}:{" "}</dt>
                      <dd className="inline">
                        {dup && text(dup.tsap_id) ? (
                          <span>
                            {text(dup.label) || (text(dup.verdict) === "same_file" ? (te ? "అదే ఫోటో ఫైల్" : "same photo file") : (te ? "దాదాపు అదే ఫోటో" : "near-identical photo"))}
                            {" · "}{te ? "ప్రొఫైల్" : "profile"} <span className="whitespace-nowrap font-mono">{text(dup.tsap_id)}</span>
                          </span>
                        ) : dup ? (
                          <span>{te ? "డూప్లికేట్ సంకేతం ఉంది కానీ ప్రొఫైల్ id లేదు." : "A duplicate signal is present but names no profile id."}</span>
                        ) : "photo_duplicate" in checks ? (
                          <span>{te ? "డూప్లికేట్ మ్యాచ్ ఏదీ దొరకలేదు." : "No duplicate match found for this photo."}</span>
                        ) : (
                          <span>{te ? "డూప్లికేట్ ఫలితం ఈ పేలోడ్‌లో లేదు — మ్యాచ్ లేదని కాదు." : "No duplicate result in this payload. That is not the same as no match."}</span>
                        )}
                      </dd>
                    </div>
                  </dl>
                  <div className="mt-2 flex gap-2">
                    <button type="button" disabled={!!busy || status !== "ready"} onClick={() => void review(it, "approved")}
                      className="flex-1 rounded-xl bg-emerald-600 text-white text-[12px] font-bold py-2 disabled:opacity-50">
                      {busy === k ? "…" : (te ? "✅ అప్రూవ్ చేయండి" : "✅ Approve")}
                    </button>
                    <button type="button" disabled={!!busy || status !== "ready" || (reasonIdx[k] ?? -1) < 0} onClick={() => void review(it, "rejected")}
                      className="flex-1 rounded-xl bg-red-600 text-white text-[12px] font-bold py-2 disabled:opacity-50">
                      {te ? "❌ డిక్లైన్ చేయండి" : "❌ Reject"}
                    </button>
                  </div>
                  <select aria-label={te ? "రివ్యూ కారణం" : "Review reason"} value={reasonIdx[k] ?? -1}
                    onChange={(e) => setReasonIdx((m) => ({ ...m, [k]: Number(e.target.value) }))}
                    className="mt-2 w-full rounded-lg border border-slate-300 text-[11px] px-2 py-1.5">
                    {/* Never default to a reason: see review() above. */}
                    <option value={-1} disabled>{te ? "కారణం ఎంచుకోండి" : "Choose a reason"}</option>
                    {REJECT_REASONS.map((r, i) => <option key={r.en} value={i}>❌ {te ? r.te : r.en}</option>)}
                  </select>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {enlarged && canPortal ? createPortal(
        <div ref={dialogRef} role="dialog" aria-modal="true" aria-label={te ? "ఫోటో పూర్తి సైజు" : "Photo at full size"}
          className="fixed inset-0 z-[100] flex flex-col gap-3 bg-black/85 p-4"
          onClick={closeEnlarged}>
          <div className="flex items-center justify-between gap-3">
            <p className="min-w-0 truncate font-mono text-[11px] text-white/80">{enlarged.tsap_id}</p>
            <button autoFocus type="button" onClick={closeEnlarged}
              className="min-h-11 shrink-0 rounded-xl bg-white px-4 py-2 text-sm font-bold text-maroon focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">
              {te ? "మూసివేయండి (Esc)" : "Close (Esc)"}
            </button>
          </div>
          <div className="flex min-h-0 flex-1 items-center justify-center">
            <div className="inline-flex max-h-full max-w-full" onClick={(event) => event.stopPropagation()}>
              <ProtectedImage src={enlarged.url} alt={`${enlarged.kind} review image unavailable`} admin
                className="max-h-full max-w-full rounded-lg object-contain" />
            </div>
          </div>
        </div>,
        document.body
      ) : null}
    </div>
  );
}
