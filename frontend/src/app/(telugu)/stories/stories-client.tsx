"use client";

import "@/components/editorial-workspace.css";
import HeroBackdrop from "@/components/HeroBackdrop";
import StoryNudge from "@/components/StoryNudge";

/**
 * 💑 WAVE 11 — Success Stories (trust + viral).
 * Public list + logged-in users story submit + like.
 */
import { useEffect, useState } from "react";
import { Duo, duo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import { apiDisplayMessage, apiGet, apiPost, TSAP_KEY } from "@/lib/api";
import FeaturedStories from "@/components/FeaturedStories";
import StatusText from "@/components/StatusText";
import { Heart, HeartHandshake, Loader2, MessageCircle, PenLine } from "lucide-react";

type Story = {
  story_id: string;
  couple_names: string;
  text: string;
  district: string;
  photo_url: string;
  likes: number;
  created_at: string;
};

function myId(): string {
  if (typeof window === "undefined") return "";
  try { return localStorage.getItem(TSAP_KEY) || ""; } catch { return ""; }
}

export default function StoriesClient() {
  const { lang } = useLang();
  const te = lang === "te";
  const [stories, setStories] = useState<Story[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [form, setForm] = useState({ text: "", couple_names: "", partner_id: "", district: "" });
  const [msg, setMsg] = useState("");
  const [sending, setSending] = useState(false);
  const [liked, setLiked] = useState<Set<string>>(new Set());

  async function load() {
    setLoading(true);
    setLoadFailed(false);
    setStories([]);
    try {
      const r = await apiGet<{ stories?: Story[] }>("/api/stories?limit=20");
      if (!r.ok || !Array.isArray(r.data?.stories)) throw new Error("Unavailable");
      setStories(r.data.stories);
    } catch { setLoadFailed(true); }
    finally { setLoading(false); }
  }
  useEffect(() => { load(); }, []);

  async function submit() {
    const tid = myId();
    if (!tid) { setMsg(te ? "🔒 ముందు లాగిన్/register చెయ్యండి — అప్పుడు story పంపొచ్చు" : "🔒 Login/register first — then you can send a story"); return; }
    if (form.text.trim().length < 20) { setMsg(te ? "⚠️ Story కొంచెం పెద్దగా రాయండి (20+ letters)" : "⚠️ Write a slightly longer story (20+ letters)"); return; }
    setSending(true);
    const r = await apiPost<{ message_telugu?: string; message_en?: string }>("/api/stories/submit", { tsap_id: tid, ...form });
    setSending(false);
    setMsg(apiDisplayMessage(r.data, te, r.ok
      ? (te ? "✅ మీ కథనం అందింది!" : "✅ Your story was received.")
      : (te ? "⚠️ కథనాన్ని పంపలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "⚠️ The story could not be submitted. Please try again.")));
    if (r.ok) setForm({ text: "", couple_names: "", partner_id: "", district: "" });
  }

  async function like(id: string) {
    if (liked.has(id)) return;
    const r = await apiPost<{ likes?: number }>(`/api/stories/${id}/like`, {});
    if (r.ok) {
      setLiked(new Set(liked).add(id));
      setStories((s) => s.map((x) => (x.story_id === id ? { ...x, likes: r.data?.likes ?? x.likes + 1 } : x)));
    }
  }

  return (
    <div className="mv-editorial-workspace mx-auto max-w-3xl px-4 py-8 pb-36">
      {/* Cinematic but content-first: the page header is a soft paper stage with
          original SVG art, no stock imagery and no invented stories. */}
      <header className="relative overflow-hidden rounded-3xl border border-gold/40 bg-gradient-to-br from-[#fffdf8] via-[#fff8e7] to-[#fdf0dd] p-5 sm:p-7 mv-stories-strip"><HeroBackdrop scene="stories-reception" />
        <span aria-hidden="true" className="pointer-events-none absolute -right-10 -top-12 h-40 w-40 rounded-full bg-[radial-gradient(circle,rgba(212,175,55,.34),transparent_66%)] blur-[6px]" />
        <p className="text-[10px] font-extrabold uppercase tracking-[.2em] text-[#8b5364]">
          {te ? "సభ్యులు పంచుకున్న క్షణాలు" : "Moments members chose to share"}
        </p>
        <h1 className="mt-1 text-2xl font-extrabold text-[#7A0C2E] sm:text-3xl">
          <HeartHandshake aria-hidden="true" className="mr-2 inline h-6 w-6 align-[-0.15em] text-[#7A0C2E]" /><Duo en="Member Stories" te="సభ్యుల కథలు" />
        </h1>
        <p className={`mt-2 max-w-xl text-sm leading-relaxed text-slate-600 ${te ? "telugu" : ""}`}>
          {te
            ? "ఇక్కడ కనిపించేవి సభ్యులు స్వయంగా పంపి, రివ్యూ తర్వాత పబ్లిష్ చేసిన కథలు మాత్రమే. కథలు లేనప్పుడు ఏమీ కనిపించవు — మేము కల్పిత కథలను చేర్చము."
            : "Everything here was submitted by a member and published after review. When there are none, nothing is shown — we never fill this page with invented stories."}
        </p>
      </header>
      <div className="mt-4"><FeaturedStories limit={6} /></div>
      <h2 className="mt-8 text-xl font-extrabold text-rose-900"><MessageCircle aria-hidden="true" className="mr-2 inline h-5 w-5 align-[-0.15em]" /><Duo en="Community stories" te="మీ కథలు" /></h2>
      <p className="mt-1 text-gray-600">
        {te ? "సభ్యులు పంపిన కథలు చెక్ తర్వాత, అందుబాటులో ఉన్నప్పుడు ఇక్కడ కనిపిస్తాయి. రిజిస్టర్ తర్వాత మొదటి 3 ఆసక్తి రిక్వెస్ట్లు FREE." : "Member-submitted stories appear here after review, when available. The first 3 interest requests are free after registration."}
      </p>

      {loading && <p role="status" className="mt-6 text-gray-500">{te ? "కథలు లోడ్ అవుతున్నాయి…" : "Stories loading…"}</p>}
      {loadFailed && <div role="alert" className="mt-6 rounded-2xl border border-amber-300 bg-amber-50 p-4">
        <p>{te ? "కథల లిస్ట్‌ను కన్ఫర్మ్ చేయలేకపోయాం. ఇది కథలు లేవని అర్థం కాదు." : "The story list could not be confirmed. This does not mean no stories are published."}</p>
        <button type="button" className="mt-2 font-bold underline" onClick={() => void load()}>{te ? "మళ్లీ ప్రయత్నించండి" : "Try again"}</button>
      </div>}
      {!loading && !loadFailed && stories.length === 0 && (
        <div className="mv-empty mt-6" role="status">
          {/* Honest empty state — designed artwork, zero placeholder stories. */}
          <svg className="mv-empty__art" width="86" height="86" viewBox="0 0 96 96" fill="none" aria-hidden="true">
            <path d="M22 62c0-11 7-19 15-19s15 8 15 19" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
            <path d="M44 62c0-9 6-16 13-16s13 7 13 16" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" opacity="0.6" />
            <path d="M17 70h62" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
            <circle cx="37" cy="30" r="6" stroke="currentColor" strokeWidth="2.2" />
            <circle cx="57" cy="34" r="5" stroke="currentColor" strokeWidth="2" opacity="0.65" />
            <path d="M70 20c2.4 2.6 2.4 5.4 0 8-2.4-2.6-2.4-5.4 0-8Z" fill="#D4AF37" />
          </svg>
          <p className="ds-empty__title">{te ? "ఇంకా పబ్లిష్ చేసిన కథలు లేవు" : "No stories published yet"}</p>
          <p className="ds-empty__text">
            {te
              ? "సభ్యులు పంపిన కథలు రివ్యూ తర్వాత, అవి అందుబాటులో ఉన్నప్పుడు ఇక్కడ కనిపిస్తాయి. మీరు కూడా పంచుకోవచ్చు — పబ్లిషింగ్ సమయం హామీ కాదు."
              : "Member-submitted stories appear here after review, once they are available. You can submit one below — publication timing is not guaranteed."}
          </p>
        </div>
      )}
      <div className="mt-6 space-y-4">
        {stories.map((s) => (
          <article key={s.story_id} className="rounded-2xl border border-rose-100 bg-white p-5 shadow-sm">
            <p className="break-words font-bold text-rose-900"><MessageCircle aria-hidden="true" className="mr-1.5 inline h-4 w-4 align-[-0.15em]" />{s.couple_names || (te ? "సభ్యుల కథనం" : "Member story")}{s.district ? ` · ${te ? s.district : apiDisplayMessage({ message_en: s.district }, false, "")}` : ""}</p>
            {s.couple_names ? <p className="mt-0.5 text-[11px] text-gray-500">{te ? "సభ్యులు తెలిపిన పేరు" : "Name supplied with the story"}</p> : null}
            <p lang={te ? "te-IN" : "en-IN"} className={`mt-2 whitespace-pre-wrap text-gray-700 ${te ? "telugu" : ""}`}>
              “{te ? s.text : apiDisplayMessage({ message_en: s.text }, false, "This story was submitted in another language. Switch to Telugu to read the original.")}”
            </p>
            <div className="mt-3 flex items-center justify-between">
              <button type="button"
                onClick={() => like(s.story_id)}
                disabled={liked.has(s.story_id)}
                aria-label={te ? `${s.likes} likes, like చెయ్యండి` : `${s.likes} likes, like it`}
                className="rounded-full bg-rose-50 px-3 py-1 text-sm font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-60"
              >
                <Heart aria-hidden="true" className="mr-1 inline h-4 w-4 align-[-0.15em]" />{s.likes} {liked.has(s.story_id) ? "· Thanks!" : ""}
              </button>
              <span className="text-xs text-gray-400">{(s.created_at || "").slice(0, 10)}</span>
            </div>
          </article>
        ))}
      </div>

      <div className="mt-10">
        <StoryNudge />
      </div>

      <div className="mt-10 rounded-2xl border border-emerald-200 bg-emerald-50/60 p-5">
        <h2 className="text-xl font-bold text-emerald-900"><PenLine aria-hidden="true" className="mr-2 inline h-5 w-5 align-[-0.15em]" />{te ? "మీ story పంపండి" : "Send your story"}</h2>
        <p className="text-sm leading-relaxed text-gray-600">{te ? "మీరు పంచుకోవాలనుకునే వివరాలనే ఇవ్వండి. పబ్లిషింగ్‌కు ముందు moderation ఉంటుంది; సమయం హామీ కాదు. Moderation ఐడీ, సంబంధం లేదా పెళ్లి వివరాలను స్వతంత్రంగా కన్ఫర్మ్ చేయదు." : "Share only details you are comfortable publishing. Stories are moderated before possible publication; no review time is guaranteed. Moderation does not independently verify identity, relationship, or wedding details."}</p>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          <label className="block text-sm font-semibold text-gray-700"><span>{te ? "ప్రచురించడానికి పేర్లు (ఐచ్ఛికం; ఒప్పుకోలుతో)" : "Names to publish (optional; with consent)"}</span>
          <input value={form.couple_names} onChange={(e) => setForm({ ...form, couple_names: e.target.value })}
            placeholder={te ? "ప్రచురించడానికి జంట పేర్లు (ఐచ్ఛికం; ఒప్పుకోలుతో)" : "Names to publish (optional; with consent)"} aria-label={te ? "ప్రచురించడానికి జంట పేర్లు" : "Names to publish"}
            className="w-full font-normal rounded-xl border px-3 py-2 text-sm outline-none focus:border-emerald-500" /></label>
          <label className="block text-sm font-semibold text-gray-700"><span>{te ? "జిల్లా" : "District"}</span>
          <input value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })}
            placeholder={te ? "జిల్లా" : "District"} aria-label={te ? "జిల్లా" : "District"}
            className="w-full font-normal rounded-xl border px-3 py-2 text-sm outline-none focus:border-emerald-500" /></label>
        </div>
        <label className="block text-sm font-semibold text-gray-700"><span>{te ? "మీ కథనం" : "Your story"}</span>
          <textarea value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })}
          placeholder={te ? "మీరు పంచుకోవడానికి అంగీకరించే వివరాలను రాయండి" : "Write the details you consent to share"} aria-label={te ? "మీ కథనం" : "Your story"}
          rows={3} className="w-full font-normal mt-2 w-full rounded-xl border px-3 py-2 text-sm outline-none focus:border-emerald-500" /></label>
        <label className="block text-sm font-semibold text-gray-700"><span>{te ? "Partner Profile ID (ఐచ్ఛికం)" : "Partner Profile ID (optional)"}</span>
          <input value={form.partner_id} onChange={(e) => setForm({ ...form, partner_id: e.target.value })}
          placeholder={te ? "భాగస్వామి ప్రొఫైల్ ID (ఐచ్ఛికం)" : "Partner Profile ID (optional)"} aria-label="Partner Profile ID"
          className="w-full font-normal mt-2 w-full rounded-xl border px-3 py-2 text-sm outline-none focus:border-emerald-500" /></label>
        <button type="button" onClick={submit} disabled={sending}
          className="mt-3 rounded-xl bg-emerald-700 px-5 py-2 font-bold text-white hover:bg-emerald-800 disabled:opacity-60">
          {sending ? (<><Loader2 aria-hidden="true" className="mr-1.5 inline h-4 w-4 animate-spin" />{te ? "పంపిస్తున్నా…" : "Sending…"}</>) : (<><HeartHandshake aria-hidden="true" className="mr-1.5 inline h-4 w-4" />{te ? "Story పంపు" : "Send story"}</>)}
        </button>
        {msg && <p role="status" className="mt-2 text-sm font-semibold text-gray-700"><StatusText text={msg} /></p>}
      </div>
    </div>
  );
}
