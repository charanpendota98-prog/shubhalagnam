import {translateMetadata} from "@/lib/locale-metadata";
import {getLocalizedPageMetadata} from "@/lib/metadata-i18n";
import type { Metadata } from "next";
import ChannelsPageClient from "./page-client";
import { ALL_CHANNELS } from "@/lib/channels";
import { DIRECTORY_PAGE_SIZE, paginate } from "@/lib/pagination";

export const metadata: Metadata = translateMetadata({
  title: "Channel Directory — Telegram & WhatsApp | Mana Vivaha",
  description: "Explore Mana Vivaha directory listings across regional, religion, community and special categories. Telegram and configured WhatsApp links are shown where available; external availability and post delivery are not guaranteed.",
  alternates: { canonical: "/channels" },
},"/channels","te");

/**
 * Page titles are derived from the one hub title string, so a change to that
 * string reaches every page of the series and nobody has to edit six titles.
 */
export function channelsPageTitle(page: number, lang: "te" | "en"): string {
  const full = getLocalizedPageMetadata("/channels", lang)?.title
    || (lang === "te" ? "ఛానల్ డైరెక్టరీ" : "Channel Directory");
  // The hub title already carries the brand, and the layout template adds it to
  // any plain title, so the page suffix goes before the brand, not after it.
  const hub = full.split(" | ")[0];
  return page <= 1 ? full : `${hub} — ${lang === "te" ? `పేజీ ${page}` : `Page ${page}`}`;
}

export function channelsPageDescription(page: number, lang: "te" | "en"): string {
  const slice = paginate(ALL_CHANNELS, page, DIRECTORY_PAGE_SIZE);
  const from = (slice.page - 1) * slice.perPage + 1;
  const to = from + slice.items.length - 1;
  return lang === "te"
    ? `ఛానల్ డైరెక్టరీలో ${slice.total} జాబితాల్లో ${from}–${to} వరకు. ఇవి లిస్టెడ్ ఎంట్రీలు; బయటి లింక్ లభ్యత ఆటోమేటిక్‌గా చెక్ చేయబడదు.`
    : `Channel directory listings ${from}–${to} of ${slice.total}. These are listed entries; external link availability is not checked automatically.`;
}

export default function ChannelsPage() {
  return <ChannelsPageClient page={1} />;
}
