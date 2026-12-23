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
  const [enabled, setEnabled] = useState(false);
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

  /* The strip the pill occupies: from the viewport bottom to its own top edge.
     Released when the bot is closed (the panel covers the page and the launcher
     is unmounted), when the bot is off, or on unmount, so nothing keeps a band
     of empty space for a control that is not on screen. */
  useEffect(() => {
    const root = document.documentElement;
    if (!enabled || open) {
      root.style.removeProperty("--help-pill-reserve");
      return;
    }
    const el = launcherRef.current;
    if (!el) return;
    const apply = () => {
      /* Two conditions put the launcher in the page's own flow, where it covers
         nothing and there is no strip to reserve:
         - a phone width, where there is no column of empty margin to float in;
         - enlarged text, where the floating box grows with the text it is
           covering. Measured at 1280 with the root font stepped: at 100% the
           pill is 44px and covers 0 on /castes and /refund, at 125% it is 55px
           and covers 1,750 px2 on /castes, at 200% it is 88px and covers 3,045
           and 3,671. 18px is below the first size that measured real coverage
           (20px), with margin. A member who enlarges text is usually a member
           who needs to; covering their words is the worst thing to do to them. */
      const rootFont = parseFloat(getComputedStyle(root).fontSize) || 16;
      const inFlow = window.innerWidth < 640 || rootFont > 18;
      el.setAttribute("data-in-flow", inFlow ? "true" : "false");
      if (inFlow) {
        root.style.removeProperty("--help-pill-reserve");
        return;
      }
      const strip = Math.ceil(window.innerHeight - el.getBoundingClientRect().top);
      if (strip > 0) root.style.setProperty("--help-pill-reserve", `${strip}px`);
      else root.style.removeProperty("--help-pill-reserve");
    };
    apply();
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(apply) : null;
    observer?.observe(el);
    window.addEventListener("resize", apply);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", apply);
      root.style.removeProperty("--help-pill-reserve");
    };
  }, [enabled, open]);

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
            : te ? "ఇప్పుడు సమాధానం ఇవ్వలేకపోతున్నాను. దయచేసి సహాయ కేంద్రంలో ticket పెట్టండి." : "I cannot answer right now. Please raise a ticket in the Help centre.",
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
  // Whether the bot is on is only known after a config round trip, so the slot
  // is in the first paint either way and the button fills it when the answer
  // arrives. Before this, the whole block mounted late and pushed the footer
  // down by its own height (136px on phones, 80px from 1024) on every page.
  // The reserved slot also keeps the footer clear of the fixed bottom nav when
  // the bot is off, which the launcher's own bottom padding used to do only
  // when the bot was on.
  //
  // The launcher is fixed and has to stay fixed - help must be reachable from
  // anywhere in a long page - but the slot it sits in never reserved the strip
  // the pill actually paints over. The slot was 92px at 390 while the pill's
  // strip (viewport bottom to its own top edge, above the tab bar) is 125px, so
  // the last 33px of the footer sat under a fixed button on every page. The pill
  // now publishes --help-pill-reserve and the slot reserves it, the same
  // contract the tab bar keeps with --bottom-nav-h. The back-to-top control
  // floats in the same band, so the slot reserves the taller of the two.
  if (!open || !enabled) return (
    <div
      className="no-print mx-auto flex w-full max-w-6xl justify-end px-4 pt-3 pb-[calc(5rem+env(safe-area-inset-bottom))] lg:pb-6"
      data-support-bot-slot
      style={{ minHeight: "var(--help-pill-reserve, 0px)" }}
      {...(enabled ? { "data-support-bot": "" } : {})}
    >
      {enabled ? (
      <button
        type="button"
        ref={launcherRef}
        onClick={() => setOpen(true)}
        aria-label={te ? "హెల్ప్ chat తెరవండి" : "Open help chat"}
        style={{backgroundColor:"#7a1f3d",color:"#fff"}}
        className="help-launcher focus-brand z-[65] inline-flex min-h-11 items-center gap-2 rounded-full px-5 py-2 text-sm font-bold shadow-sm"
      >
        <span aria-hidden="true">?</span>
        {title}
      </button>
      ) : (
        <span aria-hidden="true" className="focus-brand invisible inline-flex min-h-11 items-center gap-2 rounded-full px-5 py-2 text-sm font-bold">?</span>
      )}
    </div>
  );

  return (
    <div className="no-print fixed inset-0 z-[80] flex items-end justify-center bg-black/25 p-3" data-support-bot>
      {(
        <section
          role="dialog"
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
            {msgs.length === 0 && (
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
  );
}
