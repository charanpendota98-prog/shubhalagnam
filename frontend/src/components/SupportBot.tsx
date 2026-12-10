"use client";

/**
 * Support chat (Tier 0, no AI model). Answers come from approved help cards.
 * Rendered only when the backend says the bot is enabled; the launcher is
 * absent otherwise, so the flag-off state changes nothing on the page.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { useLang } from "@/lib/lang";
import { hasInlineHelp } from "@/lib/support-inline";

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
  // The home search card carries its own help link, so the launcher does not
  // float there: a field sits under that corner at most scroll positions. The
  // card is detected in the DOM rather than by route, because the route this
  // component sees is not always the path in the address bar.
  const [cardOnPage, setCardOnPage] = useState(false);
  const { lang } = useLang();
  const te = lang === "te";
  const [enabled, setEnabled] = useState(false);
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [ticket, setTicket] = useState("");
  const [showTicket, setShowTicket] = useState(false);
  const [trap, setTrap] = useState("");
  const sid = useRef("");
  const endRef = useRef<HTMLDivElement | null>(null);
  const launcherRef = useRef<HTMLButtonElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const wasOpen = useRef(false);

  useEffect(() => {
    let alive = true;
    const t = window.setTimeout(() => {
      fetch("/api/support-bot/config")
        .then((r) => (r.ok ? r.json() : { enabled: false }))
        .then((j) => alive && setEnabled(Boolean(j && j.enabled)))
        .catch(() => undefined);
    }, 1500);
    return () => {
      alive = false;
      window.clearTimeout(t);
    };
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [msgs, busy]);

  // The inline link in the home search card opens this panel through an event,
  // because the panel lives here and the link lives in the card.
  useEffect(() => {
    const openPanel = () => setOpen(true);
    // The card announces itself when it mounts, which is later than this
    // component, so the launcher knows to stand down on the home page.
    const cardMounted = () => setCardOnPage(true);
    window.addEventListener("tsap:support-open", openPanel);
    window.addEventListener("tsap:support-inline", cardMounted);
    return () => {
      window.removeEventListener("tsap:support-open", openPanel);
      window.removeEventListener("tsap:support-inline", cardMounted);
    };
  }, []);

  // Tell the page the bot is on, so a help link is never rendered dead.
  useEffect(() => {
    if (!enabled) return;
    document.documentElement.dataset.supportBotEnabled = "on";
    setCardOnPage(hasInlineHelp() || Boolean(document.querySelector(".home-search-card")));
    return () => { delete document.documentElement.dataset.supportBotEnabled; };
  }, [enabled]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
    else if (wasOpen.current) launcherRef.current?.focus();
    wasOpen.current = open;
  }, [open]);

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
        if (r.status === 404) setEnabled(false);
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
    const r = await post("/api/support-bot/escalate", { session_id: sid.current, topic: "other", website: trap });
    setBusy(false);
    if (r.ok) {
      const j = r.json as { ticket_id: string };
      setTicket(j.ticket_id);
      setShowTicket(false);
    } else {
      setNote(
        r.status === 429
          ? te ? "కొంత సమయం తర్వాత ప్రయత్నించండి." : "Please try again later."
          : te ? "Ticket సృష్టించలేకపోయాను. manavivaha@gmail.com కి రాయండి." : "Could not create the ticket. Please email manavivaha@gmail.com.",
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
    setNote(te ? "ఈ chat తొలగించబడింది" : "This chat was deleted");
  };

  if (!enabled) return null;
  if (cardOnPage && !open) return null;

  const title = te ? "సహాయం" : "Help";
  return (
    <div className="no-print fixed bottom-24 right-4 z-40 lg:bottom-20" data-support-bot>
      {!open ? (
        <button
          type="button"
          ref={launcherRef}
          onClick={() => setOpen(true)}
          aria-label={te ? "సహాయం chat తెరవండి" : "Open help chat"}
          className="focus-brand min-h-12 rounded-full bg-[#7a1f3d] px-4 py-2 text-sm font-bold text-white shadow-lg"
        >
          {title}
        </button>
      ) : (
        <section
          role="dialog"
          aria-label={te ? "సహాయం chat" : "Help chat"}
          className="flex h-[min(32rem,calc(100dvh-8rem))] w-[min(22rem,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl border border-[#7a1f3d]/20 bg-white shadow-2xl"
          onKeyDown={(e) => {
            if (e.key === "Escape") setOpen(false);
          }}
        >
          <header className="flex items-center justify-between bg-[#7a1f3d] px-3 py-2 text-white">
            <h2 className="text-sm font-bold">{te ? "సహాయం (అధికారిక సమాచారం నుంచి)" : "Help (from approved information)"}</h2>
            <button type="button" onClick={() => setOpen(false)} aria-label={te ? "మూసివేయండి" : "Close"} className="focus-brand min-h-11 min-w-11 rounded-full text-lg">
              ×
            </button>
          </header>
          <div className="flex-1 space-y-2 overflow-y-auto p-3 text-sm" aria-live="polite">
            {msgs.length === 0 && (
              <div>
                <p className="mb-2 text-gray-700">
                  {te ? "నేను AI కాదు. అధికారిక help సమాచారం నుంచి మాత్రమే సమాధానం ఇస్తాను. Password, OTP, card వివరాలు టైప్ చేయకండి." : "I am not an AI model. I answer only from approved help information. Do not type passwords, OTPs or card details."}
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
                {te ? `Ticket ${ticket} తయారైంది. ఈ ticket id తో manavivaha@gmail.com కి రాయండి.` : `Ticket ${ticket} created. Write to manavivaha@gmail.com quoting this id.`}
              </p>
            )}
            {showTicket && (
              <div className="rounded-xl border border-gray-300 p-2">
                <p className="text-xs">
                  {te ? "మీ ప్రశ్నను మా team కి పంపుతాం. Reply manavivaha@gmail.com నుండి వస్తుంది; ఈ ticket id తో మాకు రాయండి." : "We pass your question to our team. Write to manavivaha@gmail.com quoting the ticket id."}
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
  );
}
