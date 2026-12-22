"use client";

/**
 * Support chat (Tier 0, no AI model). Answers come from approved help cards.
 * Rendered only when the backend says the bot is enabled; the launcher is
 * absent otherwise, so the flag-off state changes nothing on the page.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { useLang } from "@/lib/lang";

type Bi = { en: string; te: string };
type Card = { id: string; topic: string; source: string; title: Bi; summary: Bi; body: Bi };
type Msg =
  | { role: "user"; text: string }
  | { role: "bot"; id: string; kind: string; cards: Card[]; text?: Bi; handoff: boolean; show: "te" | "en"; stale?: Bi };

const CHIPS: { key: string; te: string; en: string }[] = [
  { key: "register", te: "Register ఎలా చేయాలి", en: "How do I register" },
  { key: "plans", te: "Plans వివరాలు", en: "Plan details" },
  { key: "referral", te: "Referral ఎలా పనిచేస్తుంది", en: "How does referral work" },
  { key: "safety", te: "Profile report చేయడం", en: "Report a profile" },
  { key: "human", te: "మా team తో మాట్లాడండి", en: "Talk to a person" },
];

function sessionId(): string {
  try {
    const have = window.sessionStorage.getItem("mv_sb_sid");
    if (have && /^[A-Za-z0-9_-]{16,64}$/.test(have)) return have;
    const bytes = new Uint8Array(18);
    window.crypto.getRandomValues(bytes);
    const sid = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    window.sessionStorage.setItem("mv_sb_sid", sid);
    return sid;
  } catch {
    return "anon" + Math.random().toString(36).slice(2, 12).padEnd(12, "0");
  }
}

async function post(path: string, body: Record<string, unknown>) {
  try {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    let json: Record<string, unknown> = {};
    try {
      const parsed = await res.json();
      if (parsed && typeof parsed === "object") json = parsed as Record<string, unknown>;
      else return { ok: false, status: res.status, json };
    } catch {
      // A body that cannot be read is a failure, even on HTTP 2xx: fail closed.
      return { ok: false, status: res.status, json };
    }
    return { ok: res.ok, status: res.status, json };
  } catch {
    return { ok: false, status: 0, json: {} as Record<string, unknown> };
  }
}

export default function SupportBot() {
  const { lang } = useLang();
  const te = lang === "te";
  // The launcher is part of the page and does not depend on this. The config is
  // read when the panel opens, so a failed or slow read costs a member a message
  // inside the panel instead of costing them the button.
  const [configState, setConfigState] = useState<"loading" | "ready" | "unavailable">("loading");
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [ticket, setTicket] = useState("");
  const [ticketNote, setTicketNote] = useState("");
  const [showTicket, setShowTicket] = useState(false);
  const [contact, setContact] = useState("");
  const [trap, setTrap] = useState("");
  const sid = useRef("");
  const endRef = useRef<HTMLDivElement | null>(null);
  const launcherRef = useRef<HTMLButtonElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const wasOpen = useRef(false);
  const configLoaded = useRef(false);

  useEffect(() => {
    // showTicket belongs here: opening the ticket form on a short panel left the label, the hint and
    // Create ticket below the fold, so the form looked like one input with no way to send it.
    endRef.current?.scrollIntoView({ block: "end" });
  }, [msgs, busy, showTicket]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
    else if (wasOpen.current) launcherRef.current?.focus();
    wasOpen.current = open;
  }, [open]);

  const loadConfig = useCallback(() => {
    setConfigState("loading");
    fetch("/api/support-bot/config")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((j) => setConfigState(j && j.enabled ? "ready" : "unavailable"))
      .catch(() => setConfigState("unavailable"));
  }, []);

  const openPanel = useCallback(() => {
    setOpen(true);
    if (configLoaded.current) return;
    configLoaded.current = true;
    loadConfig();
  }, [loadConfig]);

  const send = useCallback(
    async (text: string) => {
      const q = text.trim().slice(0, 500);
      if (!q || busy) return;
      if (!sid.current) sid.current = sessionId();
      setInput("");
      setBusy(true);
      setNote("");
      const r = await post("/api/support-bot/chat", { session_id: sid.current, message: q });
      setBusy(false);
      const typed = r.json as { type?: unknown; message_id?: unknown };
      if (!r.ok || typeof typed.type !== "string" || typeof typed.message_id !== "string") {
        // The question is not shown as sent; give it back so nothing is lost.
        setInput(q);
        setNote(
          r.status === 429
            ? te ? "చాలా messages పంపారు. ఒక నిమిషం ఆగండి." : "Too many messages. Please wait a minute."
            : te ? "ఇప్పుడు సమాధానం ఇవ్వలేకపోతున్నాను. manavivaha@gmail.com కి రాయండి." : "I cannot answer right now. Please email manavivaha@gmail.com.",
        );
        if (r.status === 404) setConfigState("unavailable");
        return;
      }
      const j = r.json as { message_id: string; type: string; cards: Card[]; text?: Bi; handoff: boolean; lang: string; masked?: string; stale_note?: Bi | null };
      // A secret is never shown back: when the server flags one, show only its masked text.
      const shown = j.type === "pii_warning" ? String(j.masked ?? "") : q;
      setMsgs((m) => [
        ...m,
        { role: "user", text: shown },
        { role: "bot", stale: j.stale_note || undefined, id: j.message_id, kind: j.type, cards: j.cards || [], text: j.text, handoff: Boolean(j.handoff), show: j.lang === "en" ? "en" : te ? "te" : "en" },
      ]);
    },
    [busy, te],
  );

  const flip = (i: number) =>
    setMsgs((m) => m.map((x, k) => (k === i && x.role === "bot" ? { ...x, show: x.show === "te" ? "en" : "te" } : x)));

  const rate = (id: string, value: "up" | "down") => {
    void post("/api/support-bot/feedback", { session_id: sid.current, message_id: id, value, wrong_answer: value === "down" }).then((r) => {
      setNote(
        r.ok && r.json.success === true
          ? te ? "ధన్యవాదాలు" : "Thank you"
          : te ? "మీ అభిప్రాయం పంపలేకపోయాను. మళ్ళీ ప్రయత్నించండి." : "Could not send your feedback. Please try again.",
      );
    });
  };

  const escalate = async () => {
    setBusy(true);
    const r = await post("/api/support-bot/escalate", {
      session_id: sid.current, topic: "other", contact: contact.trim(), website: trap,
    });
    setBusy(false);
    if (r.ok) {
      // The server knows whether the ticket carries a way back to this member, so it writes the sentence.
      const j = r.json as { ticket_id: string; message?: { en?: string; te?: string } };
      setTicket(j.ticket_id);
      setTicketNote((te ? j.message?.te : j.message?.en) || "");
      setShowTicket(false);
    } else {
      setNote(
        r.status === 429
          ? te ? "కొంత సమయం తర్వాత ప్రయత్నించండి." : "Please try again later."
          : r.status === 400
            ? te ? "మొదట chat లో మీ ప్రశ్న రాయండి." : "Please type your question in the chat first."
            : te ? "Ticket సృష్టించలేకపోయాను. కొంత సేపటి తర్వాత మళ్ళీ ప్రయత్నించండి." : "Could not create the ticket. Please try again in a while.",
      );
    }
  };

  const forget = async () => {
    if (busy) return;
    setBusy(true);
    const r = await post("/api/support-bot/delete", { session_id: sid.current });
    setBusy(false);
    if (!r.ok) {
      setNote(te ? "ఇప్పుడు chat తొలగించలేకపోయాను. కొంత సేపటి తర్వాత మళ్ళీ ప్రయత్నించండి." : "Could not delete the chat right now. Please try again in a while.");
      return;
    }
    setMsgs([]);
    setTicket("");
    setShowTicket(false);
    setNote(te ? "ఈ chat డిలీట్ అయింది" : "This chat was deleted");
  };

  const title = te ? "సహాయం" : "Help";
  // The launcher lives in the page flow above the footer, not in a floating
  // layer: a fixed pill sat over the వధువు/వరుడు toggle on the home page, over a
  // textarea on /lagna-patrika and over the advance-money warning on /porutham.
  // Nothing that opens help may cover the page it is helping with.
  //
  // The launcher used to be rendered only when a config fetch had already answered
  // enabled:true, with an invisible placeholder holding its place until then. That
  // made the help button a function of one network round trip: absent for as long as
  // the fetch took, and absent for good if it failed. Measured on live dd05420d with
  // /api/support-bot/config aborted and separately returning 500, the button never
  // appeared at 3s, 5s or 7s, and the slot sat there empty at 136px.
  //
  // It is now part of the page. The config is read when the panel opens, so a failed
  // read is a sentence inside the panel a member is already looking at. The slot stays
  // as an empty spacer because it keeps the footer clear of the fixed bottom nav; what
  // it no longer does is reserve a button that may never come.
  return (
    <>
    <div
      className="no-print mx-auto w-full max-w-6xl px-4 pt-3 pb-[calc(5rem+env(safe-area-inset-bottom))] lg:pb-6"
      data-support-bot-slot
      aria-hidden="true"
    />
    {/* The button sits in the page's own gutter, not stretched across it: as a
        flex item of the shell's column it took the full 390px width, a full-bleed
        pill where the design has a 112px one at x=16. */}
    <div className="no-print mx-auto w-full max-w-6xl px-4">
    <button
      type="button"
      ref={launcherRef}
      onClick={openPanel}
      aria-label={te ? "సహాయం chat తెరవండి" : "Open help chat"}
      data-support-bot
      data-testid="support-launcher"
      style={{backgroundColor:"#7a1f3d",color:"#fff"}}
      className="focus-brand inline-flex min-h-11 items-center gap-2 rounded-full px-5 py-2 text-sm font-bold shadow-sm"
      hidden={open}
    >
      <span aria-hidden="true">?</span>
      {title}
    </button>
    </div>
    {open && (
    <div className="no-print fixed inset-0 z-[80] flex items-end justify-center bg-black/25 p-3" data-support-bot>
      {(
        <section
          role="dialog"
          data-testid="support-panel"
          aria-label={te ? "హెల్ప్ chat" : "Help chat"}
          className="flex h-[min(32rem,calc(100dvh-8rem))] w-[min(22rem,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl border border-[#7a1f3d]/20 bg-white shadow-2xl"
          onKeyDown={(e) => {
            if (e.key === "Escape") setOpen(false);
          }}
        >
          <header className="flex items-center justify-between bg-[#7a1f3d] px-3 py-2 text-white">
            <h2 className="text-sm font-bold">{te ? "సహాయం (అఫీషియల్ సమాచారం నుంచి)" : "Help (from approved information)"}</h2>
            <button type="button" onClick={() => setOpen(false)} aria-label={te ? "క్లోజ్ చేయండి" : "Close"} className="focus-brand min-h-11 min-w-11 rounded-full text-lg">
              ×
            </button>
          </header>
          <div className="flex-1 space-y-2 overflow-y-auto p-3 text-sm" aria-live="polite">
            {configState !== "ready" && (
              <p className="rounded-xl border border-[#7a1f3d]/20 bg-[#7a1f3d]/5 px-3 py-2 text-[#7a1f3d]" role="status" data-testid="support-bot-status">
                {configState === "loading"
                  ? te ? "సహాయం లోడ్ అవుతోంది…" : "Loading help…"
                  : te
                    ? "Help chat లోడ్ కాలేదు. కనెక్షన్ చూసి మళ్లీ ప్రయత్నించండి."
                    : "Help chat could not load. Check your connection and try again."}
              </p>
            )}
            {configState === "unavailable" && (
              <button
                type="button"
                onClick={loadConfig}
                data-testid="support-retry"
                className="focus-brand min-h-11 rounded-full bg-[#7a1f3d] px-4 py-2 text-sm font-bold text-white"
              >
                {te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}
              </button>
            )}
            {configState === "ready" && msgs.length === 0 && (
              <div>
                <p className="mb-2 text-gray-700">
                  {te ? "నేను AI కాదు. అఫీషియల్ help సమాచారం నుంచి మాత్రమే సమాధానం ఇస్తాను. Password, OTP, card వివరాలు టైప్ చేయకండి." : "I am not an AI model. I answer only from approved help information. Do not type passwords, OTPs or card details."}
                </p>
                <div className="flex flex-wrap gap-2">
                  {CHIPS.map((c) => (
                    <button key={c.key} type="button" onClick={() => void send(te ? c.te : c.en)} className="focus-brand min-h-11 rounded-full border border-[#7a1f3d]/30 px-3 py-1 text-xs font-semibold text-[#7a1f3d]">
                      {te ? c.te : c.en}
                    </button>
                  ))}
                </div>
              </div>
            )}
            {msgs.map((m, i) =>
              m.role === "user" ? (
                <p key={i} className="ml-8 rounded-xl bg-[#7a1f3d]/10 px-3 py-2">
                  {m.text}
                </p>
              ) : (
                <div key={i} className="mr-4 rounded-xl border border-gray-200 px-3 py-2">
                  {m.text && <p>{m.text[m.show]}</p>}
                  {m.stale && <p className="mt-1 font-semibold text-amber-800">{m.stale[m.show]}</p>}
                  {m.cards.map((c) => (
                    <div key={c.id} className="mt-1">
                      <p className="font-bold">{c.title[m.show]}</p>
                      <p>{m.kind === "card" ? c.body[m.show] : c.summary[m.show]}</p>
                      {m.kind === "did_you_mean" && (
                        <button type="button" onClick={() => void send(c.title[m.show])} className="focus-brand mt-1 min-h-11 rounded-full border border-[#7a1f3d]/30 px-3 text-xs font-semibold text-[#7a1f3d]">
                          {te ? "ఇదే అడిగాను" : "This one"}
                        </button>
                      )}
                    </div>
                  ))}
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                    <button type="button" onClick={() => flip(i)} className="focus-brand min-h-11 rounded-full border border-gray-300 px-3 font-semibold" aria-label={m.show === "te" ? "Show in English" : "తెలుగులో చూపించు"}>
                      {m.show === "te" ? "తెలుగు | EN" : "EN | తెలుగు"}
                    </button>
                    <button type="button" onClick={() => rate(m.id, "up")} aria-label={te ? "ఉపయోగపడింది" : "Helpful"} className="focus-brand min-h-11 rounded-full border border-gray-300 px-3 font-semibold">
                      {te ? "ఉపయోగపడింది" : "Helpful"}
                    </button>
                    <button type="button" onClick={() => rate(m.id, "down")} aria-label={te ? "సరైన సమాధానం కాదు" : "Not helpful"} className="focus-brand min-h-11 rounded-full border border-gray-300 px-3 font-semibold">
                      {te ? "సరికాదు" : "Not right"}
                    </button>
                    {(m.handoff || m.kind === "unsure") && !ticket && (
                      <button type="button" onClick={() => setShowTicket(true)} className="focus-brand min-h-11 rounded-full bg-[#7a1f3d] px-3 font-semibold text-white">
                        {te ? "మా team తో మాట్లాడండి" : "Talk to a person"}
                      </button>
                    )}
                  </div>
                </div>
              ),
            )}
            {busy && <p className="text-xs text-gray-500">{te ? "ఒక్క నిమిషం..." : "One moment..."}</p>}
            {ticket && (
              <p className="rounded-xl bg-green-50 px-3 py-2 text-green-900">
                {ticketNote || (te ? `Ticket ${ticket} తయారైంది.` : `Ticket ${ticket} created.`)}
              </p>
            )}
            {showTicket && (
              <div className="rounded-xl border border-gray-300 p-2">
                <p className="text-xs">
                  {te ? "మీ ప్రశ్నను మా team కి పంపుతాం. మీరు sign in చేసి ఉంటే, మీ profile లో నమోదు చేసిన phone లేదా email కి reply వస్తుంది." : "We pass your question to our team. If you are signed in, they reply on the phone or email registered on your profile."}
                </p>
                <label htmlFor="sb-contact" className="mt-2 block text-xs font-semibold text-gray-700">
                  {te ? "మీకు reply ఇవ్వడానికి phone లేదా email (optional)" : "Phone or email so we can reply to you (optional)"}
                </label>
                <input
                  id="sb-contact"
                  type="text"
                  inputMode="email"
                  autoComplete="email"
                  value={contact}
                  onChange={(e) => setContact(e.target.value)}
                  maxLength={120}
                  className="focus-brand mt-1 min-h-11 w-full rounded border border-gray-300 px-2 text-sm"
                  placeholder={te ? "ఉదా. 98765 43210" : "e.g. 98765 43210"}
                />
                <p className="mt-1 text-[11px] text-gray-500">
                  {te
                    ? "ఇచ్చిన contact ను ఈ ticket కి reply ఇవ్వడానికి మాత్రమే వాడతాం. ఖాళీగా వదిలేస్తే ticket record అవుతుంది, కానీ మేము మిమ్మల్ని సంప్రదించలేము."
                    : "We use this only to reply about this ticket. If you leave it blank the ticket is still recorded, but we have no way to reach you."}
                </p>
                <div aria-hidden="true" className="absolute -left-[9999px] h-0 w-0 overflow-hidden">
                  <input tabIndex={-1} aria-label="Leave this field empty" autoComplete="off" name="website" value={trap} onChange={(e) => setTrap(e.target.value)} />
                </div>
                <button type="button" onClick={() => void escalate()} disabled={busy} className="focus-brand mt-2 min-h-11 rounded-full bg-[#7a1f3d] px-4 text-xs font-bold text-white disabled:opacity-60">
                  {te ? "Ticket పెట్టండి" : "Create ticket"}
                </button>
              </div>
            )}
            {note && (
              <p role="status" className="text-xs text-gray-600">
                {note}
              </p>
            )}
            <div ref={endRef} />
          </div>
          <form
            className="flex items-center gap-2 border-t border-gray-200 p-2"
            onSubmit={(e) => {
              e.preventDefault();
              void send(input);
            }}
          >
            <label htmlFor="sb-input" className="sr-only">
              {te ? "మీ ప్రశ్న" : "Your question"}
            </label>
            <input id="sb-input" ref={inputRef} value={input} maxLength={500} onChange={(e) => setInput(e.target.value)} className="focus-brand min-h-11 flex-1 rounded-full border border-gray-300 px-3 text-sm" placeholder={te ? "మీ ప్రశ్న రాయండి" : "Type your question"} />
            <button type="submit" disabled={busy || !input.trim()} className="focus-brand min-h-11 rounded-full bg-[#7a1f3d] px-4 text-sm font-bold text-white disabled:opacity-60">
              {te ? "పంపు" : "Send"}
            </button>
          </form>
          <footer className="flex justify-between px-3 pb-2 text-[11px] text-gray-500">
            <span>{te ? "Chat 7 రోజులు మాత్రమే ఉంటుంది" : "Chats are kept 7 days"}</span>
            {msgs.length > 0 && (
              <button type="button" onClick={() => void forget()} disabled={busy} className="focus-brand min-h-11 px-2 underline disabled:opacity-60">
                {te ? "ఈ chat తొలగించు" : "Delete this chat"}
              </button>
            )}
          </footer>
        </section>
      )}
    </div>
    )}
    </>
  );
}
