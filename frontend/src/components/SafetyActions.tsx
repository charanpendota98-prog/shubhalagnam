"use client";
/**
 * Report / block controls for one other member.
 *
 * The same endpoints back the /safety page; this puts the action where the
 * interaction actually happens, on a request the member is looking at, instead
 * of asking them to remember a profile ID and type it into another page.
 *
 * Both actions are recorded for staff review. A report never reveals the
 * reporter to the other member, and a block hides both profiles from each
 * other and cancels any contact link already issued between them.
 */
import { useRef, useState } from "react";
import { Ban, Flag, CircleCheck } from "lucide-react";
import { authHeaders, readApiJson } from "@/lib/api";
import { useSession } from "@/lib/auth";
import { useLang } from "@/lib/lang";
import Link from "@/components/LocaleLink";

// The first entry is an unselected placeholder on purpose. Opening the form with
// "Fake profile" already chosen would let a distracted member accuse someone of
// being fake while meaning "asked for money".
const CATEGORIES = [
  { key: "", en: "Choose a reason", te: "కారణం ఎంచుకోండి" },
  { key: "fake_profile", en: "Fake profile", te: "నకిలీ ప్రొఫైల్" },
  { key: "advance_money", en: "Asked for money", te: "ముందు డబ్బు అడిగారు" },
  { key: "harassment", en: "Harassment or abuse", te: "వేధింపు / అసభ్య మాటలు" },
  { key: "wrong_photo", en: "Photo is not them", te: "ఫోటో వేరే వ్యక్తిది" },
  { key: "already_married", en: "Already married", te: "ఇప్పటికే పెళ్లి అయ్యింది" },
  { key: "spam", en: "Spam or advertising", te: "స్పామ్ / ప్రకటనలు" },
  { key: "other", en: "Something else", te: "ఇతర" },
];

type Props = { targetId: string; compact?: boolean };

export default function SafetyActions({ targetId, compact = false }: Props) {
  const { lang } = useLang();
  const te = lang === "te";
  const { tsapId, authenticated } = useSession();
  const [open, setOpen] = useState<"report" | "block" | "">("");
  const [category, setCategory] = useState("");
  const [detail, setDetail] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const categoryRef = useRef<HTMLSelectElement | null>(null);

  if (!targetId) return null;
  if (!authenticated || !tsapId) {
    return (
      <Link href="/login" className="text-[12px] font-bold text-[#7A0C2E] underline">
        {te ? "ఫిర్యాదు చేయాలంటే లాగిన్ అవ్వండి" : "Sign in to report or block"}
      </Link>
    );
  }

  async function submitReport() {
    if (!category) {
      setMsg({
        ok: false,
        text: te ? "ముందు కారణం ఎంచుకోండి." : "Choose a reason before sending the report.",
      });
      categoryRef.current?.focus();
      return;
    }
    setBusy(true);
    setMsg(null);
    try {
      const response = await fetch("/api/report", {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({
          reporter_id: tsapId,
          target_id: targetId,
          category,
          detail: detail.trim(),
        }),
      });
      const data = await readApiJson(response);
      if (!response.ok || data?.success !== true) throw new Error("report failed");
      setMsg({ ok: true, text: te ? "ఫిర్యాదు నమోదైంది — మా బృందం చూస్తుంది." : "Report sent for review." });
      setOpen("");
      setDetail("");
      setCategory("");
    } catch {
      setMsg({
        ok: false,
        text: te ? "ఫిర్యాదు పంపలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "The report was not sent. Please retry.",
      });
    } finally {
      setBusy(false);
    }
  }

  async function submitBlock() {
    setBusy(true);
    setMsg(null);
    try {
      const response = await fetch("/api/block", {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({ tsap_id: tsapId, block_id: targetId, reason: "member_block" }),
      });
      const data = await readApiJson(response);
      if (!response.ok || data?.success !== true) throw new Error("block failed");
      setMsg({
        ok: true,
        text: te ? "బ్లాక్ అయ్యింది — ఇరువురూ ఒకరినొకరు చూడలేరు." : "Blocked. Neither profile sees the other.",
      });
      setOpen("");
    } catch {
      setMsg({
        ok: false,
        text: te ? "బ్లాక్ చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "The block was not saved. Please retry.",
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={compact ? "mt-2" : "mt-3"}>
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => setOpen(open === "report" ? "" : "report")}
          aria-expanded={open === "report"}
          className="inline-flex min-h-9 items-center gap-1.5 text-[12px] font-bold text-rose-800 underline"
        >
          <Flag aria-hidden="true" className="h-3.5 w-3.5" /> {te ? "ఫిర్యాదు" : "Report"}
        </button>
        <button
          type="button"
          onClick={() => setOpen(open === "block" ? "" : "block")}
          aria-expanded={open === "block"}
          className="inline-flex min-h-9 items-center gap-1.5 text-[12px] font-bold text-slate-700 underline"
        >
          <Ban aria-hidden="true" className="h-3.5 w-3.5" /> {te ? "బ్లాక్" : "Block"}
        </button>
      </div>

      {open === "report" && (
        <div className="mt-2 rounded-xl border border-rose-200 bg-rose-50/60 p-3">
          <label className="block text-[12px] font-bold text-rose-900" htmlFor={`report-cat-${targetId}`}>
            {te ? "కారణం" : "Reason"}
          </label>
          <select
            id={`report-cat-${targetId}`}
            ref={categoryRef}
            value={category}
            aria-invalid={!category}
            onChange={(event) => setCategory(event.target.value)}
            className="mt-1 w-full rounded-lg border border-rose-200 bg-white px-2 py-2 text-sm"
          >
            {CATEGORIES.map((item) => (
              <option key={item.key} value={item.key}>
                {te ? item.te : item.en}
              </option>
            ))}
          </select>
          <label className="mt-2 block text-[12px] font-bold text-rose-900" htmlFor={`report-note-${targetId}`}>
            {te ? "వివరాలు (ఐచ్ఛికం)" : "Details (optional)"}
          </label>
          <textarea
            id={`report-note-${targetId}`}
            value={detail}
            maxLength={500}
            onChange={(event) => setDetail(event.target.value)}
            rows={2}
            className="mt-1 w-full rounded-lg border border-rose-200 bg-white px-2 py-2 text-sm"
          />
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => void submitReport()}
              disabled={busy}
              className="min-h-9 rounded-lg bg-rose-700 px-3 py-2 text-[12px] font-bold text-white disabled:opacity-50"
            >
              {busy ? (te ? "పంపుతోంది…" : "Sending…") : te ? "ఫిర్యాదు పంపండి" : "Send report"}
            </button>
            <button
              type="button"
              onClick={() => setOpen("")}
              disabled={busy}
              className="min-h-9 rounded-lg border border-rose-200 px-3 py-2 text-[12px] font-bold text-rose-900 disabled:opacity-50"
            >
              {te ? "రద్దు" : "Cancel"}
            </button>
          </div>
        </div>
      )}

      {open === "block" && (
        <div className="mt-2 rounded-xl border border-slate-200 bg-slate-50 p-3">
          <p className="text-[12px] text-slate-800">
            {te
              ? "బ్లాక్ చేస్తే ఇరువురూ ఒకరినొకరు చూడలేరు, కొత్త రిక్వెస్ట్‌లు పంపలేరు. ఇప్పటికే ఇచ్చిన సంప్రదింపు లింక్ కూడా రద్దవుతుంది."
              : "Blocking hides both profiles from each other, stops new requests, and cancels any contact link already issued."}
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => void submitBlock()}
              disabled={busy}
              className="min-h-9 rounded-lg bg-slate-800 px-3 py-2 text-[12px] font-bold text-white disabled:opacity-50"
            >
              {busy ? (te ? "సేవ్ అవుతోంది…" : "Saving…") : te ? "బ్లాక్ చేయండి" : "Block this profile"}
            </button>
            <button
              type="button"
              onClick={() => setOpen("")}
              disabled={busy}
              className="min-h-9 rounded-lg border border-slate-300 px-3 py-2 text-[12px] font-bold text-slate-800 disabled:opacity-50"
            >
              {te ? "వద్దు" : "Cancel"}
            </button>
          </div>
        </div>
      )}

      {msg && (
        <p role={msg.ok ? "status" : "alert"} data-testid="safety-action-message"
           className={`mt-2 text-[12px] font-bold ${msg.ok ? "text-emerald-800" : "text-rose-800"}`}>
          {msg.ok && <CircleCheck aria-hidden="true" className="mr-1 inline-block h-3.5 w-3.5" />}
          {msg.text}
        </p>
      )}
    </div>
  );
}
