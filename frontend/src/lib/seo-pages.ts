/**
 * MANA VIVAHA — PROGRAMMATIC SEO PAGES 🔎
 * =======================================
 * Top matrimony sites 1 lakh+ pages tho Google nunchi free traffic teesukuntayi
 * (Shaadi: "reddy bride hyderabad" → landing page). Manam kooda ade chestham —
 * 18 caste CLUSTERS × 2 roles × districts = **500+ landing pages**, anni auto-generate.
 *
 * URL pattern:  /castes/reddy-bride-hyderabad
 *               /castes/kamma-groom
 *               /castes/mala-bride-warangal
 */
import { ALL_CHANNELS } from "./channels";
import { canonicalKeyFor, publicSlugFor } from "./public-slugs.mjs";

// emoji/glyphs teesi plain name (TS target tho compatible regex — \p{L} es6+ kavali)
const stripEmoji = (s: string) =>
  s.replace(/[^A-Za-z0-9\s&|/.,'()-]/g, "").replace(/\s+/g, " ").trim();

export type ChannelRef = {
  key: string;
  username: string;
  link: string;
  deepLink: string;
  desc: string;
  routingEligible: boolean;
  name: string;
  hashtags: string[];
  wave?: number;
};

/** The tradition a directory record belongs to. One directory, keyed by religion. */
export type Religion = "Hindu" | "Muslim" | "Christian";

export type CasteInfo = {
  key: string;         // "reddy" (caste key — channel key kaadu)
  religion: Religion;  // which tradition this record belongs to
  name: string;        // "Reddy"
  full: string;        // "Reddy Matrimony"
  split: boolean;      // True = bride + groom channels separate (caste prakaram)
  bride?: ChannelRef;
  groom?: ChannelRef;
  username: string;    // default (bride channel) — purathana code ki
  link: string;
  deepLink: string;
  desc: string;
  routingEligible: boolean;
  hashtags: string[];
};

const CH_BY_KEY: Map<string, any> = new Map(ALL_CHANNELS.map((c: any) => [c.key, c]));

function channelRef(c: any): ChannelRef {
  return { key: c.key, username: c.username, link: c.link, deepLink: c.deepLink, desc: c.desc,
           routingEligible: !!c.routingEligible, name: c.name, hashtags: c.hashtags || [], wave: c.wave };
}

/** Caste + role ki correct channel — split unte caste×gender, lekapote mixed channel. */
export function channelForCaste(casteKey: string, role: Role): ChannelRef | null {
  const split = CH_BY_KEY.get(`c_${casteKey}_${role}`);        // pedda cluster → bride/groom separate
  const single = CH_BY_KEY.get(`c_${casteKey}`);               // cluster single channel (both genders)
  const legacy = CH_BY_KEY.get(casteKey);                      // purathana key (safety)
  const ch = split || single || legacy;
  return ch ? channelRef(ch) : null;
}

/** True ayithe bride/groom channels **veru veru** unnai (single cluster lo okate channel) */
export function channelSplit(casteKey: string): boolean {
  const b = CH_BY_KEY.get(`c_${casteKey}_bride`);
  const g = CH_BY_KEY.get(`c_${casteKey}_groom`);
  return !!(b && g && b.username !== g.username);
}

/** L3 channels nunchi unique caste keys (caste×gender + mixed rendu nunchi) */
function casteKeysInOrder(): string[] {
  const order: string[] = [];
  const seen = new Set<string>();
  for (const c of ALL_CHANNELS as any[]) {
    if (c.tier !== "L3_CASTE") continue;
    let k: string = c.key;
    if (k.startsWith("c_")) k = k.slice(2).replace(/_(bride|groom)$/, "");
    if (!seen.has(k)) { seen.add(k); order.push(k); }
  }
  return order;
}

/** Channel title nunchi caste peru — "Reddy Brides" / "Koppula Velama Matrimony" → "Reddy" / "Koppula Velama" */
function casteDisplayName(key: string, channelName: string): string {
  const clean = stripEmoji(channelName).split("|")[0].trim();
  const stripped = clean
    .replace(/\s*(Brides|Grooms|Matrimony)$/i, "")
    .trim();
  if (stripped) return stripped;
  return key.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase());
}

/* Every record below comes from the L3_CASTE tier of the channel registry, and every
   channel in that tier is Hindu. So the religion is set HERE, once, rather than on 38
   records: the day the list stops being Hindu-only, this is the one line that changes,
   and the records that are not Hindu cannot be introduced by forgetting a field on each
   one. Nothing else about the record set moves with it. */
const HUB_RELIGION: Religion = "Hindu";

export const CASTES: CasteInfo[] = casteKeysInOrder().map((key) => {
  const bride = channelForCaste(key, "bride");
  const groom = channelForCaste(key, "groom");
  const base = bride || groom;
  if (!base) return null;                     // channel ledu → ee caste page generate cheyyaku
  const name = casteDisplayName(key, base.name);
  return {
    key,
    religion: HUB_RELIGION,
    name,
    full: `${name} Matrimony`,
    split: channelSplit(key),
    bride: bride || undefined,
    groom: groom || undefined,
    username: base.username,
    link: base.link,
    deepLink: base.deepLink,
    desc: base.desc,
    routingEligible: base.routingEligible,
    hashtags: base.hashtags,
  };
}).filter(Boolean) as CasteInfo[];

export type DistrictInfo = { slug: string; name: string; state: "TS" | "AP" };

export const DISTRICTS: DistrictInfo[] = [
  { slug: "hyderabad", name: "Hyderabad", state: "TS" },
  { slug: "rangareddy", name: "Rangareddy", state: "TS" },
  { slug: "medchal", name: "Medchal-Malkajgiri", state: "TS" },
  { slug: "nalgonda", name: "Nalgonda", state: "TS" },
  { slug: "warangal", name: "Warangal", state: "TS" },
  { slug: "karimnagar", name: "Karimnagar", state: "TS" },
  { slug: "khammam", name: "Khammam", state: "TS" },
  { slug: "nizamabad", name: "Nizamabad", state: "TS" },
  { slug: "mahbubnagar", name: "Mahabubnagar", state: "TS" },
  { slug: "medak", name: "Medak", state: "TS" },
  { slug: "adilabad", name: "Adilabad", state: "TS" },
  { slug: "suryapet", name: "Suryapet", state: "TS" },
  { slug: "siddipet", name: "Siddipet", state: "TS" },
  { slug: "sangareddy", name: "Sangareddy", state: "TS" },
  { slug: "vijayawada", name: "Vijayawada", state: "AP" },
  { slug: "guntur", name: "Guntur", state: "AP" },
  { slug: "visakhapatnam", name: "Visakhapatnam", state: "AP" },
  { slug: "tirupati", name: "Tirupati", state: "AP" },
  { slug: "nellore", name: "Nellore", state: "AP" },
  { slug: "kurnool", name: "Kurnool", state: "AP" },
  { slug: "rajahmundry", name: "Rajahmundry", state: "AP" },
  { slug: "kakinada", name: "Kakinada", state: "AP" },
  { slug: "anantapur", name: "Anantapur", state: "AP" },
  { slug: "chittoor", name: "Chittoor", state: "AP" },
];

export type Role = "bride" | "groom";

export function buildSlug(casteKey: string, role: Role, districtSlug?: string) {
  // The address uses the community's public slug, not necessarily its channel key
  // (lib/public-slugs.mjs explains the one place they differ and why the key stays).
  const slug = publicSlugFor(casteKey);
  return districtSlug ? `${slug}-${role}-${districtSlug}` : `${slug}-${role}`;
}

export function parseSlug(slug: string): { caste: CasteInfo; role: Role; district?: DistrictInfo } | null {
  const parts = (slug || "").toLowerCase().split("-").filter(Boolean);
  const roleIdx = parts.findIndex((p) => p === "bride" || p === "groom");
  if (roleIdx <= 0) return null;
  // A renamed slug resolves back to its channel key; the old slug still parses, so a
  // missed redirect renders the right page with the new slug as its canonical instead
  // of 404ing a URL that was live for months.
  const casteKey = canonicalKeyFor(parts.slice(0, roleIdx).join("_"));
  const role = parts[roleIdx] as Role;
  const districtSlug = parts.slice(roleIdx + 1).join("-");
  const caste = CASTES.find((c) => c.key === casteKey || c.key.replace(/_/g, "-") === parts.slice(0, roleIdx).join("-"));
  if (!caste) return null;
  const district = districtSlug ? DISTRICTS.find((d) => d.slug === districtSlug) : undefined;
  if (districtSlug && !district) return null;
  return { caste, role, district };
}

/** Sitemap / generateStaticParams ki — community × role, no district. */
export function allSeoSlugs(): string[] {
  const out: string[] = [];
  for (const c of CASTES) {
    out.push(buildSlug(c.key, "bride"));
    out.push(buildSlug(c.key, "groom"));
  }
  return out;
}

/**
 * Community × role × district slugs for the first `limit` communities.
 *
 * These pages already exist and answer real searches ("Reddy brides in
 * Warangal"), but nothing linked into them, so crawlers never found them.
 *
 * What decides which communities are expanded is the registry's launch wave,
 * not a measurement of demand. `CASTES` is generated from
 * backend/channels_config.py in the order that file lists the clusters, and the
 * first eight are exactly the clusters it marks wave 1 and wave 2: reddy,
 * kamma, kapu, then velama, brahmin, vysya, yadava_goud, mala. Wave 3 begins at
 * raju_kshatriya, so `limit: 8` is that boundary rather than an arbitrary cut.
 *
 * Why the boundary is defensible: a district page for a community with no
 * inventory is a thin doorway page, and the launch waves are the closest thing
 * this codebase has to a priority order. Nothing here counts published profiles
 * per community or per district, so this is a priority decision, not evidence
 * that the pages have anything behind them. An earlier version of this comment
 * claimed the expansion happened "where the community itself has enough demand";
 * no such test exists. If inventory counts ever become available to the build,
 * the honest version of this function takes them as an argument.
 */
export function districtSeoSlugs(limit = 0): string[] {
  if (!Number.isFinite(limit) || limit <= 0) return [];
  const out: string[] = [];
  for (const c of CASTES.slice(0, Math.floor(limit))) {
    for (const d of DISTRICTS) {
      out.push(buildSlug(c.key, "bride", d.slug));
      out.push(buildSlug(c.key, "groom", d.slug));
    }
  }
  return out;
}

export const SEO_PAGE_COUNT = allSeoSlugs().length;
export const SEO_DISTRICT_PAGE_COUNT = districtSeoSlugs(8).length;
