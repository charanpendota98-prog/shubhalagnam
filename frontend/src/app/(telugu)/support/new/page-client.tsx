"use client";

import { useState } from "react";

import Link from "@/components/LocaleLink";
import { apiDisplayMessage } from "@/lib/api";
import { useLang } from "@/lib/lang";

/**
 * /support/new - raise a ticket with no session at all.
 *
 * This exists for the person who cannot sign in: locked out, logged out and harassed, or erased
 * and trying to reach a human. So it asks for nothing that requires an account - what happened,
 * and optionally an address to answer on - and it hands back a link that is the only way to the
 * ticket, because the address may be the very thing they cannot open.
 */
export default function NewPublicTicket() {
  const { lang } = useLang();
  const te = lang === "te";
  const [note, setNote] = useState("");
  const [contact, setContact] = useState("");
  const [trap, setTrap] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState<{ id: string; path: string; text: string } | null>(null);

  const submit = async () => {
    if (note.trim().length < 10 || busy) return;
    setBusy(true);
    setError("");
    try {
      const r = await fetch("/api/support-bot/public-ticket", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ note: note.trim(), contact: contact.trim(), topic: "other", website: trap }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.success !== true) throw new Error(apiDisplayMessage(d, te, String(r.status)));
      setDone({
        id: String(d.ticket_id || ""),
        path: String(d.message?.status_path || ""),
        text: String((te ? d.message?.te : d.message?.en) || ""),
      });
      setNote("");
      setContact("");
    } catch {
      setError(te
        ? "Ticket సృష్టించలేకపోయాం. కొంత సేపటి తర్వాత మళ్ళీ ప్రయత్నించండి."
        : "We could not raise the ticket. Please try again in a while.");
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-10 space-y-4">
        <h1 className="text-xl font-bold text-[#7A0C2E]">
          {te ? "మీ ticket తయారైంది" : "Your ticket is raised"}
        </h1>
        <p role="status" className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-sm text-emerald-950">
          {done.text}
        </p>
        {done.path && (
          <p>
            <Link href={done.path} className="font-bold underline">
              {te ? "మా answer ఇక్కడ చూడండి" : "Read our answer here"}
            </Link>
          </p>
        )}
        <p className="text-xs text-slate-600">
          {te
            ? "ఈ link వేరే ఎవరికీ పంపకండి. దాన్ని తెరిచిన వాళ్ళు ఈ ticket చదవగలరు."
            : "Do not share this link. Anyone who opens it can read this ticket."}
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl px-4 py-10 space-y-4">
      <header className="space-y-1">
        <h1 className="text-xl font-bold text-[#7A0C2E]">
          {te ? "మాట్లాడాలని ఉందా? ఇక్కడ రాయండి" : "Need a person? Write to us here"}
        </h1>
        <p className="text-sm text-slate-700">
          {te
            ? "మీరు sign in చేయలేకపోయినా ఈ form వాడవచ్చు. మీరు రాసినది మా team చదుస్తుంది."
            : "You can use this form even if you cannot sign in. Our team reads what you write."}
        </p>
      </header>

      <label htmlFor="pt-note" className="block text-sm font-semibold">
        {te ? "ఏం జరిగింది?" : "What happened?"}
      </label>
      <textarea
        id="pt-note"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        rows={5}
        maxLength={1000}
        className="w-full rounded-xl border border-slate-300 p-3 text-sm focus-brand"
        placeholder={te ? "మీ సమస్యను వివరంగా రాయండి…" : "Describe what happened…"}
      />

      <label htmlFor="pt-contact" className="block text-sm font-semibold">
        {te ? "Email లేదా phone (optional)" : "Email or phone (optional)"}
      </label>
      <input
        id="pt-contact"
        value={contact}
        onChange={(e) => setContact(e.target.value)}
        maxLength={120}
        className="w-full rounded-xl border border-slate-300 p-3 text-sm focus-brand"
        placeholder={te ? "ఉదా. name@example.com" : "e.g. name@example.com"}
      />
      <p className="text-[11px] text-slate-500">
        {te
          ? "మీరు తెరవగలిగే address ఇవ్వండి. ఇవ్వకపోయినా ticket record అవుతుంది, answer ఈ link లో కనిపిస్తుంది."
          : "Give an address you can still open. Without one the ticket is still recorded, and the answer appears at the link."}
      </p>

      {/* Honeypot: a real person never fills this, and the route stores nothing when it is filled. */}
      <div aria-hidden="true" className="absolute -left-[9999px] h-0 w-0 overflow-hidden">
        <input tabIndex={-1} aria-label="Leave this field empty" autoComplete="off" name="website"
               value={trap} onChange={(e) => setTrap(e.target.value)} />
      </div>

      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}

      <button
        type="button"
        onClick={() => void submit()}
        disabled={busy || note.trim().length < 10}
        className="min-h-11 rounded-full bg-[#7A0C2E] px-5 text-sm font-bold text-white disabled:opacity-50 focus-brand"
      >
        {te ? "Ticket పెట్టండి" : "Raise the ticket"}
      </button>
    </div>
  );
}
