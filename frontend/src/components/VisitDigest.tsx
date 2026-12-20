"use client";

/**
 * SINCE YOUR LAST VISIT (defect 4 on the /me review)
 * ==================================================
 * A signed-in member opening /me should see what changed for them since the
 * last time they looked, instead of having to hunt through tabs: interests
 * waiting for an answer, replies to the requests they sent, the current state
 * of the profile itself, and the credit balance.
 *
 * Every number here comes from this account's own records. The comparison
 * point is a timestamp this browser stored on the previous visit, so a first
 * visit on a device says so plainly instead of pretending everything is new.
 */
import { memberVisibility } from "@/lib/member-visibility";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "@/components/LocaleLink";
import { ArrowRight, CreditCard, Heart, MessageSquareReply, UserRoundCheck } from "lucide-react";
import { apiGet } from "@/lib/api";
import { useLang } from "@/lib/lang";

type Row = Record<string, any>;

const SEEN_KEY = (tsapId: string) => `tsap_me_last_seen:${tsapId}`;

function readSeen(tsapId: string): string {
  try {
    return localStorage.getItem(SEEN_KEY(tsapId)) || "";
  } catch {
    return "";
  }
}

function stamp(tsapId: string) {
  try {
    localStorage.setItem(SEEN_KEY(tsapId), new Date().toISOString());
  } catch {
    /* private mode: the digest then reads as a first visit */
  }
}

/** Only a real, parseable timestamp counts; anything else is "no previous visit". */
function sinceValue(raw: string): number | null {
  if (!raw) return null;
  const ms = Date.parse(raw);
  return Number.isFinite(ms) ? ms : null;
}

function isAfter(value: unknown, since: number): boolean {
  if (typeof value !== "string" || !value) return false;
  const ms = Date.parse(value);
  return Number.isFinite(ms) && ms > since;
}

type Digest = {
  newInterests: number;
  pendingInterests: number;
  replies: number;
  acceptedReplies: number;
  credits: number;
  profileState: "listed" | "hidden" | "pending" | "rejected" | "draft" | "unknown";
};

export default function VisitDigest({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [digest, setDigest] = useState<Digest | null>(null);
  const [hasPrevious, setHasPrevious] = useState(false);
  const [previousVisit, setPreviousVisit] = useState("");
  const epoch = useRef(0);

  const load = useCallback(async () => {
    if (!myId) return;
    const current = ++epoch.current;
    setState("loading");
    const seenRaw = readSeen(myId);
    const seen = sinceValue(seenRaw);
    try {
      const [inbox, sent, credits, profile] = await Promise.all([
        apiGet<Row>(`/api/interest/inbox/${encodeURIComponent(myId)}`),
        apiGet<Row>(`/api/interest/sent/${encodeURIComponent(myId)}`),
        apiGet<Row>(`/api/credits/${encodeURIComponent(myId)}`),
        apiGet<Row>(`/api/profile/${encodeURIComponent(myId)}`),
      ]);
      if (current !== epoch.current) return;
      if (!inbox.ok || !sent.ok || !credits.ok) throw new Error("digest unavailable");

      const received: Row[] = Array.isArray(inbox.data?.received) ? inbox.data.received : [];
      const sentItems: Row[] = Array.isArray(sent.data?.sent) ? sent.data.sent : [];
      const answered = sentItems.filter((item) => ["accepted", "declined"].includes(String(item.status)));

      // Same derivation the badge uses, so the two never disagree. Folding
      // "rejected" into "pending" here told a rejected member their profile was
      // in review, contradicting the badge above it.
      const state = memberVisibility(profile.ok ? profile.data?.profile : null);
      const profileState: Digest["profileState"] = !profile.ok
        ? "unknown"
        : state === "hidden"
        ? "hidden"
        : state === "pending"
        ? "pending"
        : state === "rejected"
        ? "rejected"
        : state === "draft"
        ? "draft"
        : "listed";

      setDigest({
        newInterests: seen === null ? received.filter((item) => String(item.status) === "pending").length
          : received.filter((item) => isAfter(item.created_at, seen)).length,
        pendingInterests: received.filter((item) => String(item.status) === "pending").length,
        replies: seen === null ? answered.length : answered.filter((item) => isAfter(item.status_at, seen)).length,
        acceptedReplies: answered.filter((item) => String(item.status) === "accepted").length,
        credits: typeof credits.data?.credits === "number" ? credits.data.credits : 0,
        profileState,
      });
      setHasPrevious(seen !== null);
      setPreviousVisit(seenRaw);
      setState("ready");
      // Stamp only after a successful read, so a failed load never hides what
      // the member has not actually been shown.
      stamp(myId);
    } catch {
      if (current === epoch.current) setState("error");
    }
  }, [myId]);

  useEffect(() => {
    void load();
    return () => { epoch.current++; };
  }, [load]);

  if (state === "loading") {
    return (
      <div className="mv-surface mv-surface__body text-xs font-semibold text-slate-500">
        {te ? "మీ చివరి సందర్శన తర్వాత ఏం జరిగిందో చూస్తున్నాం…" : "Checking what changed since your last visit…"}
      </div>
    );
  }
  if (state === "error" || !digest) {
    return (
      <div role="alert" className="mv-surface mv-surface__body border-amber-200 bg-amber-50 text-amber-900">
        <p className="text-xs font-semibold">
          {te ? "మీ తాజా మార్పులు చూపించలేకపోయాం." : "Your recent changes could not be loaded."}
        </p>
        <button type="button" onClick={() => { void load(); }} className="mt-2 min-h-11 rounded-xl border px-4 text-xs font-bold">
          {te ? "మళ్లీ ప్రయత్నించండి" : "Retry"}
        </button>
      </div>
    );
  }

  const profileText = digest.profileState === "listed"
    ? (te ? "ప్రొఫైల్ వెతుకుడులో కనిపిస్తోంది" : "Profile is in public search")
    : digest.profileState === "hidden"
    ? (te ? "ప్రొఫైల్ దాచబడింది" : "Profile is hidden")
    : digest.profileState === "pending"
    ? (te ? "ప్రొఫైల్ రివ్యూలో ఉంది" : "Profile is in review")
    : digest.profileState === "rejected"
    ? (te ? "ప్రొఫైల్ ఆమోదం కాలేదు" : "Profile was not approved")
    : digest.profileState === "draft"
    ? (te ? "ఇంకా రివ్యూకి పంపలేదు" : "Not submitted yet")
    : (te ? "ప్రొఫైల్ స్టేటస్ తెలియలేదు" : "Profile state unknown");

  const tiles = [
    {
      icon: Heart,
      value: digest.newInterests,
      label: hasPrevious
        ? (te ? "కొత్త ఆసక్తి రిక్వెస్ట్‌లు" : "New interests")
        : (te ? "మీకు వచ్చిన ఆసక్తి రిక్వెస్ట్‌లు" : "Interests you have received"),
      note: digest.pendingInterests > 0
        ? (te ? `${digest.pendingInterests} సమాధానం ఇవ్వాల్సినవి` : `${digest.pendingInterests} waiting for your answer`)
        : (te ? "సమాధానం ఇవ్వాల్సినవి లేవు" : "Nothing waiting for you"),
      href: "/requests",
    },
    {
      icon: MessageSquareReply,
      value: digest.replies,
      label: hasPrevious
        ? (te ? "కొత్త సమాధానాలు" : "New replies")
        : (te ? "మీ రిక్వెస్ట్‌లకు సమాధానాలు" : "Replies to your requests"),
      note: digest.acceptedReplies > 0
        ? (te ? `${digest.acceptedReplies} అంగీకారం` : `${digest.acceptedReplies} accepted in total`)
        : (te ? "ఇంకా అంగీకారాలు లేవు" : "No accepted requests yet"),
      href: "/requests",
    },
    {
      icon: CreditCard,
      value: digest.credits,
      label: te ? "మిగిలిన క్రెడిట్లు" : "Credits left",
      note: digest.credits > 0
        ? (te ? "ఒక ఆసక్తి రిక్వెస్ట్‌కు 1 క్రెడిట్" : "One credit sends one interest")
        : (te ? "రిక్వెస్ట్ పంపాలంటే క్రెడిట్ కావాలి" : "A credit is needed to send an interest"),
      href: "/pricing",
    },
  ];

  return (
    <section className="mv-surface mv-surface__body space-y-3" aria-label={te ? "మీ చివరి సందర్శన తర్వాత" : "Since your last visit"}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-sm font-black text-maroon">
          {te ? "మీ చివరి సందర్శన తర్వాత" : "Since your last visit"}
        </h2>
        <p className="text-[11px] font-semibold text-slate-500">
          {hasPrevious
            ? (te ? "ఈ పరికరంలో మీ మునుపటి సందర్శనతో పోల్చాము" : "Compared with your previous visit on this device")
            : (te ? "ఈ పరికరంలో ఇది మీ మొదటి సందర్శన — ఇప్పుడు ఉన్న స్థితి మాత్రమే చూపిస్తున్నాం" : "First visit on this device, so this is your current state, not a change")}
        </p>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        {tiles.map((tile) => {
          const Icon = tile.icon;
          return (
            <Link key={tile.label} href={tile.href} className="mv-rowblock flex items-start gap-2.5 p-3 transition hover:border-gold">
              <Icon aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-maroon" />
              <span className="min-w-0">
                <span className="block text-lg font-black leading-none text-[#7A0C2E]">{tile.value}</span>
                <span className="mt-1 block text-[11px] font-bold text-slate-700">{tile.label}</span>
                <span className="mt-0.5 block text-[11px] text-slate-500">{tile.note}</span>
              </span>
            </Link>
          );
        })}
      </div>

      <p className="flex items-center gap-1.5 text-[11px] font-bold text-slate-700">
        <UserRoundCheck aria-hidden="true" className="h-4 w-4 shrink-0 text-maroon" />
        <span>{profileText}</span>
      </p>

      <p className="text-[11px] text-slate-500">
        {te
          ? "ఈ లెక్కలు మీ ఖాతా రికార్డుల నుంచే. గత సందర్శన సమయం ఈ browser లో మాత్రమే నిల్వ ఉంటుంది."
          : "These counts come from your own account records. The previous-visit time is stored only in this browser."}
      </p>
    </section>
  );
}
