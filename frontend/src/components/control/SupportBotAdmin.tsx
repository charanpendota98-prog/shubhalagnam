"use client";

/**
 * Support bot panel for /control (owner session). Shows the unanswered queue,
 * thumbs-down answers, escalation tickets (max 50 rows each) and the kill switch.
 * The bot also needs MANA_VIVAHA_SUPPORT_BOT_ENABLED=1 on the server.
 */
import { useCallback, useEffect, useState } from "react";

import { useLang } from "@/lib/lang";
import { apiDisplayMessage, readApiJson } from "@/lib/api";

type Me = { role: string; username: string; csrf: string };
type Overview = {
  killed: boolean;
  enabled_env: boolean;
  retention_days: number;
  turns_kept: number;
  daily: Record<string, Record<string, number>>;
  top_unanswered: { q: string; count: number; off_topic?: boolean }[];
  thumbs_down: { id: string; at: string; q: string; cards: string[]; wrong: boolean }[];
  tickets: {
    id: string; at: string; topic: string; status: string;
    tsap_id?: string; reachable?: boolean; staff_visible?: boolean; contact?: string;
    replies?: { at: string; author: string; text: string }[];
    reply_accepted?: boolean; reply_to?: string; reply_detail?: string; reply_at?: string;
    reply_email?: string;   // computed by the server with the same function the send uses
    called_at?: string; called_by?: string;
    email_accepted?: boolean; email_to?: string; notified?: boolean;
  }[];
};

function ReplyBox({ ticketId, csrf, disabled, unreachable, lastReply, delivered, detail }: {
  ticketId: string;
  csrf: string;
  disabled: boolean;
  unreachable: boolean;
  lastReply: { at: string; author: string; text: string } | null;
  delivered?: boolean;
  detail?: string;
}) {
  const te = useLang().lang === "te";
  const tr = (a: string, b: string) => (te ? a : b);
  const [text, setText] = useState("");
  const [result, setResult] = useState<string>("");
  const [busy, setBusy] = useState(false);

  const send = async () => {
    if (!text.trim()) return;
    setBusy(true);
    setResult("");
    try {
      const r = await fetch(`/api/control/support-bot/ticket/${encodeURIComponent(ticketId)}/reply`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-Control-CSRF": csrf },
        body: JSON.stringify({ reply: text }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(apiDisplayMessage(d, te, `HTTP ${r.status}`));
      setResult(
        d.delivered
          ? `${tr("పంపింది", "sent")} → ${d.to}`
          : `${tr("పంపలేదు", "NOT delivered")}: ${d.reason || "unknown"}`,
      );
      setText("");
    } catch (e) {
      setResult(`${tr("పంపలేదు", "NOT delivered")}: ${e instanceof Error ? e.message : "error"}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="flex w-full flex-wrap items-center gap-2">
      <label className="sr-only" htmlFor={`rp-${ticketId}`}>{tr("Reply", "Reply")} {ticketId}</label>
      <textarea
        id={`rp-${ticketId}`}
        value={text}
        onChange={(e) => setText(e.target.value)}
        disabled={disabled || busy}
        rows={2}
        maxLength={2000}
        placeholder={tr("మెంబర్ కి reply రాయండి", "Write the reply the member will receive")}
        className="focus-brand min-h-11 w-full rounded border border-gray-300 px-2 py-1 text-sm"
      />
      <button type="button" onClick={() => void send()} disabled={disabled || busy || !text.trim()}
              className="focus-brand min-h-11 rounded bg-[#7a1f3d] px-3 text-xs font-bold text-white disabled:opacity-60">
        {tr("Reply పంపండి", "Send reply")}
      </button>
      {unreachable && (
        <span className="text-amber-700">
          {tr("ఈ ticket కి address లేదు - reply deliver అవ్వదు", "no address on this ticket - the reply will NOT be delivered")}
        </span>
      )}
      {lastReply && (
        <span className="text-gray-600">
          {tr("చివరి reply", "last reply")}: {lastReply.text.slice(0, 60)}
          {delivered === false && ` · ${tr("deliver కాలేదు", "not delivered")}${detail ? ` (${detail})` : ""}`}
        </span>
      )}
      {result && <span role="status" className="text-sm font-bold">{result}</span>}
    </span>
  );
}

export default function SupportBotAdmin({ me }: { me: Me }) {
  const te = useLang().lang === "te";
  const tr = (a: string, b: string) => (te ? a : b);
  const [data, setData] = useState<Overview | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setErr("");
    try {
      const r = await fetch("/api/control/support-bot/overview", { credentials: "include", cache: "no-store" });
      const d = await readApiJson<Record<string, unknown>>(r);
      if (!r.ok || d.success !== true) throw new Error(`HTTP ${r.status}`);
      setData(d as unknown as Overview);
    } catch {
      setErr(tr("Load కాలేదు. మళ్లీ ప్రయత్నించండి.", "Could not load. Try again."));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [te]);

  useEffect(() => {
    void load();
  }, [load]);

  const post = async (path: string, body: Record<string, unknown>) => {
    setBusy(true);
    setErr("");
    try {
      const r = await fetch(path, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-Control-CSRF": me.csrf },
        body: JSON.stringify(body),
      });
      const d = await readApiJson<Record<string, unknown>>(r);
      if (!r.ok || d.success !== true) throw new Error(`HTTP ${r.status}`);
      await load();
    } catch {
      setErr(tr("మార్పు సేవ్ కాలేదు.", "The change was not saved."));
    } finally {
      setBusy(false);
    }
  };

  if (!data) return <p role="status">{err || tr("Loading...", "Loading...")}</p>;
  const state = !data.enabled_env
    ? tr("OFF (server flag కాదు)", "OFF (server flag not set)")
    : data.killed
      ? tr("OFF (kill switch)", "OFF (kill switch is on)")
      : tr("ON", "ON");
  return (
    <div className="space-y-4 text-sm">
      <section aria-label={tr("Bot స్టేటస్", "Bot status")} className="flex flex-wrap items-center gap-3">
        <h2 className="text-base font-black">{tr("Support bot", "Support bot")}</h2>
        <span className="rounded-full bg-gray-100 px-3 py-1 font-bold" data-testid="bot-state">{state}</span>
        <button
          type="button"
          disabled={busy}
          onClick={() => void post("/api/control/support-bot/kill", { killed: !data.killed })}
          className="focus-brand min-h-11 rounded-full bg-[#7a1f3d] px-4 font-bold text-white disabled:opacity-60"
        >
          {data.killed ? tr("Kill switch తీసివేయి", "Turn kill switch off") : tr("Bot ని ఆపు (kill switch)", "Stop the bot (kill switch)")}
        </button>
        <span className="text-gray-600">
          {tr(`Chats ${data.retention_days} రోజులు ఉంటాయి. ఇప్పుడు ${data.turns_kept} turns.`, `Chats kept ${data.retention_days} days. ${data.turns_kept} turns now.`)}
        </span>
      </section>
      {err && <p role="alert" className="text-red-700">{err}</p>}

      <section aria-label={tr("సమాధానం లేని ప్రశ్నలు", "Unanswered questions")}>
        <h3 className="font-bold">{tr("సమాధానం లేని ప్రశ్నలు", "Unanswered questions")}</h3>
        {data.top_unanswered.length === 0 ? <p className="text-gray-600">{tr("ఏవీ లేవు", "None")}</p> : (
          <ul className="list-disc pl-5">
            {data.top_unanswered.map((u, i) => (
              <li key={i}>{u.q} <span className="text-gray-500">x{u.count}</span>{u.off_topic ? <span className="ml-2 rounded bg-gray-100 px-1 text-xs text-gray-600">{tr("విషయం బయట", "off-topic")}</span> : null}</li>
            ))}
          </ul>
        )}
      </section>

      <section aria-label={tr("తప్పు సమాధానాలు", "Thumbs-down answers")}>
        <h3 className="font-bold">{tr("Thumbs-down సమాధానాలు", "Thumbs-down answers")}</h3>
        {data.thumbs_down.length === 0 ? <p className="text-gray-600">{tr("ఏవీ లేవు", "None")}</p> : (
          <ul className="list-disc pl-5">
            {data.thumbs_down.map((t) => (
              <li key={t.id}>{t.q} <span className="text-gray-500">[{t.cards.join(", ") || "-"}]{t.wrong ? " wrong" : ""}</span></li>
            ))}
          </ul>
        )}
      </section>

      <section aria-label={tr("Tickets", "Tickets")}>
        <h3 className="font-bold">{tr("Escalation tickets", "Escalation tickets")}</h3>
        {data.tickets.length === 0 ? <p className="text-gray-600">{tr("ఏవీ లేవు", "None")}</p> : (
          <ul className="space-y-2">
            {data.tickets.map((t) => (
              <li key={t.id} className="flex flex-wrap items-center gap-2">
                <span className="font-mono">{t.id}</span>
                <span>{t.topic}</span>
                <span className="font-mono text-gray-700">
                  {t.tsap_id ? t.tsap_id : tr("sign in చేయలేదు", "not signed in")}
                </span>
                {t.contact && (
                  <span className="font-mono text-emerald-800">{tr("reply contact", "reply contact")}: {t.contact}</span>
                )}
                {t.reachable === false && !t.contact && (
                  <span className="text-amber-700">{tr("సంప్రదించే route లేదు", "no contact route")}</span>
                )}
                {/* provider acceptance only: a mailbox can bounce after the API takes the message */}
                <span className="text-gray-500">
                  {t.email_to
                    ? `${tr("provider తీసుకుంది", "provider accepted")} → ${t.email_to}`
                    : tr("staff email పంపలేదు", "no staff email sent")}
                </span>
                {/* A reply is recorded on the ticket whether or not it can be sent, and the
                    staff member is told which it was. Typing an answer into a void is the defect
                    this line exists to make impossible. */}
                <ReplyBox
                  ticketId={t.id}
                  csrf={me.csrf}
                  disabled={busy}
                  unreachable={!t.reply_email}
                  lastReply={t.replies && t.replies.length > 0 ? t.replies[t.replies.length - 1] : null}
                  delivered={t.reply_accepted}
                  detail={t.reply_detail}
                />
                {/* The one route that exists when a ticket has no address. Without it a ticket
                    someone rang looks exactly like one nobody touched. */}
                {t.called_at ? (
                  <span className="text-emerald-800">
                    {tr("ఫోన్ చేశారు", "called")}: {t.called_at.slice(0, 10)}{t.called_by ? ` (${t.called_by})` : ""}
                  </span>
                ) : (!t.reply_email && t.contact) ? (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void post(`/api/control/support-bot/ticket/${encodeURIComponent(t.id)}/called`, {})}
                    className="focus-brand min-h-11 rounded border border-gray-400 px-3 text-xs font-bold disabled:opacity-60"
                  >
                    {tr("ఫోన్ చేశాను", "I called this member")}
                  </button>
                ) : null}
                <label className="sr-only" htmlFor={`st-${t.id}`}>{tr("Status", "Status")} {t.id}</label>
                <select
                  id={`st-${t.id}`}
                  value={t.status}
                  disabled={busy}
                  onChange={(e) => void post(`/api/control/support-bot/ticket/${encodeURIComponent(t.id)}/status`, { status: e.target.value })}
                  className="focus-brand min-h-11 rounded border border-gray-300 px-2"
                >
                  <option value="open">open</option>
                  <option value="in_progress">in_progress</option>
                  <option value="closed">closed</option>
                </select>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
