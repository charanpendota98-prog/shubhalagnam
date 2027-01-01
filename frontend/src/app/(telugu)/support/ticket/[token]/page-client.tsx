"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { useLang } from "@/lib/lang";

/**
 * /support/ticket/[token] - the one ticket this link opens, and nothing else.
 *
 * The token is the whole credential: the person reading this may be locked out of their account
 * and unable to open the address they gave, which is exactly why the page exists. So it is
 * read-only by design - no action here needs a session - and a wrong token is a plain "not found"
 * rather than anything that would confirm a ticket exists.
 */
type Ticket = {
  id: string;
  at: string;
  topic: string;
  status: string;
  note: string;
  replies: { at: string; text: string }[];
};

export default function PublicTicketPage() {
  const { lang } = useLang();
  const te = lang === "te";
  const params = useParams<{ token: string }>();
  const token = String(params?.token || "");
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "missing" | "error">("loading");

  const load = useCallback(async () => {
    if (!token) return;
    setState("loading");
    try {
      const r = await fetch(`/api/support-bot/public-ticket/${encodeURIComponent(token)}`, {
        credentials: "omit",
        cache: "no-store",
      });
      if (r.status === 404) { setState("missing"); return; }
      if (!r.ok) throw new Error(String(r.status));
      const d = await r.json();
      const t = d?.ticket;
      if (!t || typeof t.id !== "string" || !Array.isArray(t.replies)) throw new Error("bad shape");
      setTicket(t as Ticket);
      setState("ready");
    } catch {
      setState("error");
    }
  }, [token]);

  useEffect(() => { void load(); }, [load]);

  return (
    <div className="mx-auto max-w-2xl px-4 py-10 space-y-4">
      <h1 className="text-xl font-bold text-[#7A0C2E]">
        {te ? "మీ ticket" : "Your ticket"}
      </h1>

      {state === "loading" && <p role="status" className="text-sm text-slate-600">{te ? "లోడ్ అవుతోంది…" : "Loading…"}</p>}

      {state === "missing" && (
        <p role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
          {te
            ? "ఈ link కి ticket కనిపించలేదు. Link పూర్తిగా కాపీ అయిందో చూసుకోండి."
            : "No ticket was found for this link. Check that the whole link was copied."}
        </p>
      )}

      {state === "error" && (
        <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
          <p>{te ? "లోడ్ కాలేదు. ఇది ఖాళీ ఫలితం కాదు." : "Could not load. This is not an empty result."}</p>
          <button type="button" onClick={() => void load()} className="mt-2 min-h-11 rounded-lg border border-amber-500 px-3 font-bold">
            {te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}
          </button>
        </div>
      )}

      {state === "ready" && ticket && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span className="font-mono font-bold text-[#7A0C2E]">{ticket.id}</span>
            <span className="rounded-full border bg-white px-2 py-0.5 text-[10px] uppercase">{ticket.status}</span>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm">
            <b>{te ? "మీరు" : "You"}:</b> {ticket.note}
          </div>
          {ticket.replies.length === 0 ? (
            <p className="text-sm text-slate-600">
              {te ? "మా team ఇంకా answer ఇవ్వలేదు. ఈ link ఉంచుకోండి." : "Our team has not answered yet. Keep this link."}
            </p>
          ) : (
            ticket.replies.map((r, i) => (
              <div key={`${r.at}-${i}`} className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-950">
                <b>{te ? "మా team" : "Support"}:</b> {r.text}
                <div className="mt-1 text-[10px] text-emerald-800">{r.at.slice(0, 10)}</div>
              </div>
            ))
          )}
          <p className="text-xs text-slate-600">
            {te
              ? "ఈ link వేరే ఎవరికీ పంపకండి. దాన్ని తెరిచిన వాళ్ళు ఈ ticket చదవగలరు."
              : "Do not share this link. Anyone who opens it can read this ticket."}
          </p>
        </div>
      )}
    </div>
  );
}
