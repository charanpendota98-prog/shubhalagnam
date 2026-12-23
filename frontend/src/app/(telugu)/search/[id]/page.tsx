import { apiDisplayMessage, readApiJson } from "@/lib/api";
import { cache } from "react";
import type { Metadata } from "next";
import { headers } from "next/headers";
import { CHANNEL_STATS } from "@/lib/channels";
import { serializeJsonLd } from "@/lib/safe-json-ld";
import { serverReadNoStore } from "@/lib/server-read.mjs";
import ProfileView from "./ProfileView";

/**
 * 🖼️ /search/[id] — SERVER wrapper (SEO + WhatsApp/Telegram OG preview)
 * ====================================================================
 * Mundu ee page "use client" matrame — anduke per-profile title/description/OG image
 * pettalem (WhatsApp lo link pampinappudu photo preview rakunde). Ippudu:
 *   • generateMetadata → per-profile title, description, og:image (backend Pillow tho generate ayyedi)
 *   • <ProfileView />   → asalu advanced client UI (filters, interest, number reveal…)
 * Backend fail aithe safe fallback (site eppudu kanipistundi).
 */
const SITE = (process.env.SITE_URL || "https://manavivaha.in").replace(/\/$/, "");
const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";

/**
 * 🌐 Request host ni batti absolute URL (staging / preview / prod — anni chotla OG pani cheyyali).
 * SITE_URL set unte adi ne vadutham (production lo manavivaha.in).
 */
async function siteBase(): Promise<string> {
  if (process.env.SITE_URL) return SITE;
  try {
    const h = await headers();
    const host = h.get("x-forwarded-host") || h.get("host");
    const proto = h.get("x-forwarded-proto") || "https";
    if (host) return `${proto}://${host}`;
  } catch { /* static build lo skip */ }
  return SITE;
}

/* ONE READ PER REQUEST, NOT THREE.
   Three places used to read the same profile URL for one page view: this metadata
   function, the 404 decision below, and the layout's title check. Each read spent a unit
   of the backend's per-IP search budget, and the page is the only thing on the site that
   spends it for an ordinary profile view.
   `cache` is per-request only: between requests nothing is reused, so a profile that is
   deleted or withdrawn between renders is still seen the next time. What changes is that
   the reads inside one render share one GET instead of repeating it.
   No cache on purpose otherwise: this is what the share link's title, description and OG
   image are built from, and the read carries the render deadline (lib/server-read.mjs), so
   a backend that accepts the connection and never answers costs this page its profile
   metadata, not its render. */
const readProfileRaw = cache(async (id: string): Promise<{ ok: boolean; status: number; body: string }> => {
  try {
    const r = await serverReadNoStore(`${BACKEND}/api/search/${encodeURIComponent(id)}`);
    return { ok: r.ok, status: r.status, body: await r.text() };
  } catch {
    return { ok: false, status: 0, body: "" };
  }
});

/* A status of 0 means the read never answered; 502 keeps Response's constructor happy and
   readApiJson treats it the same way it treated the thrown case before. */
function rawAsResponse(raw: { ok: boolean; status: number; body: string }): Response {
  return new Response(raw.body, {
    status: raw.status >= 200 && raw.status <= 599 ? raw.status : 502,
    headers: { "content-type": "application/json" },
  });
}

async function fetchProfile(id: string) {
  const raw = await readProfileRaw(id);
  if (!raw.ok) return null;
  const d = await readApiJson(rawAsResponse(raw));
  return (d && (d.profile || d)) as Record<string, any> | null;
}

/**
 * Does this profile exist? The page itself is client-rendered, so the route has
 * to ask the backend once, server-side, to be able to answer an unknown id with
 * a real 404 instead of a 200 that only looks like a not-found page.
 *
 * Only a 404 that says a profile was not found counts as "missing". A 404 with
 * any other body (a wrong BACKEND_URL, a proxy answering for a path it does not
 * serve, an outage page) is "unknown" and the page keeps rendering as before —
 * a misconfigured API must never turn every profile into a 404.
 */
const PROFILE_NOT_FOUND = /profile[^.]*not found/i;

export async function profileState(id: string): Promise<"found" | "missing" | "unknown"> {
  const raw = await readProfileRaw(id);
  if (raw.status === 404) {
    let detail = "";
    try {
      const parsed = JSON.parse(raw.body) as { detail?: unknown };
      detail = typeof parsed?.detail === "string" ? parsed.detail : "";
    } catch { /* not JSON: not a profile answer */ }
    return PROFILE_NOT_FOUND.test(detail) ? "missing" : "unknown";
  }
  return raw.ok ? "found" : "unknown";
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id: rawId } = await params;
  const id = String(rawId || "").toUpperCase();
  const p = await fetchProfile(id);
  const name = p?.full_name ? String(p.full_name).trim() : "Telugu Matrimony Profile";
  const englishTerm = (value: unknown) => apiDisplayMessage({ message_en: String(value ?? "") }, false, "");
  const bits = [
    p?.age ? `${p.age} years` : "",
    englishTerm(p?.caste),
    englishTerm(p?.education),
    englishTerm(p?.job),
    englishTerm(p?.district),
  ].filter(Boolean).join(" • ");
  const title = `${name} (${id})${bits ? ` — ${bits}` : " — Member Profile"} | Mana Vivaha (మన వివాహ)`;
  const description = p
    ? `${bits ? `${bits}. ` : ""}Member-submitted profile on Mana Vivaha. Profile details are not independently verified. Contact details are available in account views only after the profile owner accepts an interest request.`
    : `Member profiles on Mana Vivaha across Telangana and Andhra Pradesh. Profile details are not independently verified; contact sharing follows profile-owner acceptance.`;
  const base = await siteBase();
  // The share card has to be a URL that resolves. A profile that is not available to
  // this request - unknown, deleted, pending, or anonymous - gets the site card, so
  // the head, the Open Graph and Twitter tags and the streamed metadata payload all
  // declare the same image. Declaring the profile route unconditionally made the
  // not-found response carry two different og:image values at once, one of which
  // answered 404.
  const ogImage = p
    ? `${base}/api/og/profile/${encodeURIComponent(id)}.png`
    : `${base}/og-image.png`;
  const caste = englishTerm(p?.caste);
  return {
    title: { absolute: title },
    description,
    alternates: { canonical: `${base}/search/${encodeURIComponent(id)}`,languages:{"te-IN":`/search/${encodeURIComponent(id)}`,"en-IN":`/en/search/${encodeURIComponent(id)}`,"x-default":`/search/${encodeURIComponent(id)}`} },
    openGraph: {
      title,
      description,
      url: `${base}/search/${encodeURIComponent(id)}`,
      siteName: "Mana Vivaha (మన వివాహ)",
      type: "profile",
      locale: "en_IN",
      images: [{ url: ogImage, width: 1200, height: 630, alt: title }],
    },
    twitter: { card: "summary_large_image", title, description, images: [ogImage] },
    robots: { index: false, follow: false },
    other: { "profile:tsap_id": id, ...(caste ? { "profile:caste": caste } : {}) },
  };
}

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const base = await siteBase();
  const { id: rawId } = await params;
  // Unknown profile id answers the site's own not-found page with a 404 status,
  // so crawlers, uptime checks and stale links are told the truth.
  // The 404 STATUS for a profile that does not exist is decided in src/proxy.ts, not by a
  // throw here: in this app a thrown notFound() serves the framework's bare error document
  // (no lang, no header, no nav, no panel), which is a blank page to a visitor. The proxy
  // answers 404 while this page renders the app's own document, and the client shows the
  // "profile not available" state from the same probe. A backend that is down is "unknown"
  // there and passes through, so an outage never reads as a missing member.
  // 🌊 WAVE 23 — SECURITY: JSON-LD script-breakout fix (</script> in URL id)
  const safeId = String(rawId || "").replace(/[<>"']/g, "").slice(0, 40);
  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: serializeJsonLd({
            "@context": "https://schema.org",
            "@type": "Person",
            identifier: safeId,
            url: `${base}/search/${encodeURIComponent(safeId)}`,
            name: "Mana Vivaha member profile (మన వివాహ)",
            description: "Member-submitted Telugu matrimony profile. Profile details are not independently verified; contact sharing follows profile-owner acceptance.",
            isPartOf: { "@type": "WebSite", name: "Mana Vivaha (మన వివాహ)", url: base },
          }),
        }}
      />
      <ProfileView />
    </>
  );
}
