/**
 * The one place that knows which wedding scene exists, where its file is, what it shows and
 * whose wedding it is.
 *
 * Every decorative still on the site is listed here and has a creation record beside it in
 * `public/editorial/scenes/<name>.provenance.json`. The rules the set is built to:
 *
 *  - wedding scenes, not flower close-ups: mandapam, homam, garland exchange, pelli choopulu,
 *    church wedding, nikah, families, mehndi and jewellery all appear;
 *  - made for Mana Vivaha; nothing downloaded, no stock, no reference imagery;
 *  - never a member photo, and never presented as a testimonial or a real couple;
 *  - no text, label, caption, logo or watermark written anywhere in the frame;
 *  - one scene per page, so the same photograph never shows twice on the site.
 *
 * `faith` is whose wedding the scene shows. "All" means the frame carries no ritual object, so it
 * suits every community and is the safe default for a page that serves all three.
 *
 * Wiring: `HeroBackdrop` takes a `scene`, `SceneStage` forwards one, `FaithBand` maps
 * `HOME_HERO_SCENES`, `/register` walks `REGISTER_STEP_SCENES`. A page that passes no scene gets
 * `DEFAULT_HERO_SCENE`.
 *
 * WHICH SET EACH SURFACE SERVES (2026-12-27). This is the boundary, written down because a tag is
 * a claim and the pixels are the fact:
 *
 *  - Public pages that serve all three communities take a frame tagged "All" that carries no
 *    ritual object. A frame tagged "All" that shows a Hindu wedding is a bug in the frame, not in
 *    the tag: it is re-made, never retagged. Five detail frames were re-made for this reason on
 *    2026-12-27 (detail-requests, detail-shortlist, detail-saved, detail-pricing, detail-safety).
 *  - Signed-in member surfaces take the member's own declared community frame through
 *    `memberScene()`: first-christian-unity for a Christian member, first-muslim for a Muslim
 *    member. A member who declared no community, whose session could not be read, or who is not
 *    signed in, falls back to the page's own neutral frame. `/login` is always neutral: it is the
 *    page where nobody's community is known yet.
 *  - THE MUSLIM SET IS ONE FRAME. `first-muslim` (a plate of dates, a blank nikah document, a
 *    rose-water sprinkler, jasmine) is the only unambiguous Muslim still on the site and it is
 *    pending a second. `band-muslim` is a hennaed hand on emerald silk, which crosses all three
 *    communities in Telangana and is not a Muslim marker on its own. Do not let a banqueting-hall
 *    image stand in for a second Muslim frame.
 *  - `member-stage-neutral` IS RETIRED. It is tagged "All" and carries a lit brass lamp and
 *    kumkum-red silk, so it reads Hindu on the pixels. It stays in this map so its provenance
 *    record keeps its reason, and it is served nowhere.
 *  - Motion is unchanged: one surface, the home hero. The member surfaces take stills only.
 */

export type WeddingSceneKey =
  | "neutral-hero"
  | "home-cinema"
  | "home-cinema-mobile"
  | "home-note-pelli-choopulu"
  | "member-stage-neutral"
  | "first-christian-unity"
  | "first-muslim"
  | "muhurtham-cinema"
  | "porutham-cinema"
  | "muhurtham-homam"
  | "porutham-jathakam"
  | "band-hindu"
  | "band-christian"
  | "band-muslim"
  | "search-families"
  | "stories-reception"
  | "blog-church-wide"
  | "blog-article-lunch"
  | "vendors-nikah-hall"
  | "register-haldi"
  | "register-mehndi"
  | "register-jewellery"
  | "register-garland"
  | "compare-tea"
  | "detail-requests"
  | "detail-shortlist"
  | "detail-saved"
  | "detail-pricing"
  | "detail-safety";

export type WeddingScene = {
  /** File under /editorial/scenes, served as-is. */
  src: string;
  width: number;
  height: number;
  faith: "Hindu" | "Christian" | "Muslim" | "All";
  /** What the frame shows, for a reader who cannot see it. Never names a real person. */
  alt: { en: string; te: string };
  /**
   * An upright re-composition of the same scene for phones, when the wide frame loses its
   * subject in a narrow viewport.
   */
  srcPhone?: string;
  /**
   * A silent camera-move loop cut from this scene, for the one page that wants motion. The
   * still above stays the poster, so nothing flashes and the page is complete without the clip.
   */
  motion?: { wide: string; tall: string };
};

export const WEDDING_SCENES: Record<WeddingSceneKey, WeddingScene> = {
  "neutral-hero": {
    src: "/editorial/scenes/neutral-hero-wide.webp",
    srcPhone: "/editorial/scenes/neutral-hero-tall.webp",
    width: 1800,
    height: 771,
    faith: "All",
    alt: {
      en: "Ivory and gold silk falling over a dark polished wooden table, three loose jasmine blossoms beside it in late-afternoon light",
      te: "చీకటి మెరుగైన కలప మేజాపై ఐవరీ, బంగారు పట్టు, పక్కన మూడు మల్లెపువ్వులు, సాయంత్రపు వెలుగు",
    },
  },
  "home-cinema": {
    src: "/editorial/scenes/home-cinema.webp",
    srcPhone: "/editorial/scenes/home-cinema-mobile.webp",
    width: 1800,
    height: 771,
    faith: "Hindu",
    alt: {
      en: "The groom's hands lifting a jasmine garland over the bride's head, mandapam lamps dissolving into warm bokeh behind",
      te: "పెళ్లి మండపంలో వధువు తలపై మల్లెపువ్వుల హారం ఎత్తుతున్న వరుడి చేతులు",
    },
    motion: {
      wide: "/editorial/motion/home-cinema-wide.mp4",
      tall: "/editorial/motion/home-cinema-tall.mp4",
    },
  },
  "home-cinema-mobile": {
    src: "/editorial/scenes/home-cinema-mobile.webp",
    width: 900,
    height: 1125,
    faith: "Hindu",
    alt: {
      en: "Upright view of the groom's hands lowering a jasmine garland onto the bride's braided hair, mandapam lamps behind",
      te: "వధువు జడపై మల్లెపువ్వుల హారం పెడుతున్న వరుడి చేతులు, వెనుక మండపపు దీపాలు",
    },
  },
  "home-note-pelli-choopulu": {
    src: "/editorial/scenes/home-note-pelli-choopulu.webp",
    width: 960,
    height: 720,
    faith: "Hindu",
    alt: {
      en: "A first meeting: the bride seated with a brass tray, her family seated opposite",
      te: "మొదటి పరిచయం: ఇత్తడి ట్రేతో కూర్చున్న వధువు, ఎదురుగా కూర్చున్న ఆమె కుటుంబం",
    },
  },
  "member-stage-neutral": {
    /* RETIRED 2026-12-27: tagged "All", reads Hindu on the pixels (lit brass lamp, kumkum-red
       silk). Kept in the map only so its provenance record keeps its reason; served nowhere. */
    src: "/editorial/scenes/member-stage-neutral.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "Wedding table with brass tumblers, jasmine, ivory silk and laddus, an oil lamp out of focus",
      te: "ఇత్తడి గ్లాసులు, మల్లెపువ్వులు, పట్టు, లడ్డూలతో పెళ్లి టేబుల్",
    },
  },
  "muhurtham-cinema": {
    src: "/editorial/scenes/muhurtham-cinema.webp",
    width: 1800,
    height: 771,
    faith: "Hindu",
    alt: {
      en: "Mandapam at dusk with oil lamps and marigold strings out of focus, guests as soft shapes",
      te: "సాయంత్రం నూనె దీపాలు, బంతిపూల దారాలతో అలంకరించిన మండపం",
    },
  },
  "porutham-cinema": {
    src: "/editorial/scenes/porutham-cinema.webp",
    width: 1800,
    height: 771,
    faith: "Hindu",
    alt: {
      en: "Hennaed hands and gold bangles beside a small brass kumkum box on red silk",
      te: "ఎరుపు పట్టుపై గోరింటాకు చేతులు, బంగారు గాజులు, కుంకుమ పెట్టె",
    },
  },
  "muhurtham-homam": {
    src: "/editorial/scenes/muhurtham-homam.webp",
    width: 1600,
    height: 900,
    faith: "Hindu",
    alt: {
      en: "A priest offering ghee at the wedding homam, the couple's hands joined over a coconut",
      te: "హోమంలో నెయ్యి సమర్పిస్తున్న పురోహితుడు, కొబ్బరికాయపై వధూవరుల చేతులు",
    },
  },
  "porutham-jathakam": {
    src: "/editorial/scenes/porutham-jathakam.webp",
    width: 1600,
    height: 900,
    faith: "Hindu",
    alt: {
      en: "Two families reading a palm-leaf horoscope together over a brass plate",
      te: "ఇత్తడి పళ్లెంపై తాటాకు జాతకం చూస్తున్న రెండు కుటుంబాలు",
    },
  },
  "band-hindu": {
    src: "/editorial/scenes/band-hindu.webp",
    srcPhone: "/editorial/scenes/band-hindu-480.webp",
    width: 1100,
    height: 825,
    faith: "Hindu",
    alt: {
      en: "Jasmine woven into the bride's braid, the groom's hand settling a strand of flowers",
      te: "వధువు జడలో మల్లెపువ్వులు, జుట్టును సర్దుతున్న వరుడి చేయి",
    },
  },
  "band-christian": {
    src: "/editorial/scenes/band-christian.webp",
    srcPhone: "/editorial/scenes/band-christian-480.webp",
    width: 1100,
    height: 825,
    faith: "Christian",
    alt: {
      en: "A bride's hands holding a white rose and jasmine bouquet inside a church, stained glass behind",
      te: "చర్చిలో తెల్ల రోజా, మల్లెపువ్వుల బొకే పట్టుకున్న వధువు చేతులు",
    },
  },
  "band-muslim": {
    src: "/editorial/scenes/band-muslim.webp",
    srcPhone: "/editorial/scenes/band-muslim-480.webp",
    width: 1100,
    height: 825,
    faith: "Muslim",
    alt: {
      en: "A bride's hennaed hands and gold bangles resting on emerald silk",
      te: "పచ్చని పట్టుపై గోరింటాకు చేతులు, బంగారు గాజులు",
    },
  },
  /* The first frame for a member who has DECLARED a community. Served on signed-in member
     surfaces through `memberScene()`, never on the home hero and never to a visitor who has not
     said who they are. The Christian marker is one lit unity candle in a clear glass holder (not
     brass: brass plus flame is the shape of a diya whatever the wax is doing) and two plain gold
     bands; there is no church interior here, because blog-church-wide already carries that. */
  "first-christian-unity": {
    src: "/editorial/scenes/first-christian-unity-wide.webp",
    srcPhone: "/editorial/scenes/first-christian-unity-tall.webp",
    width: 1800,
    height: 771,
    faith: "Christian",
    alt: {
      en: "A lit unity candle in a clear glass holder, white roses and jasmine on plain ivory linen, and two plain gold wedding bands on a dark polished wooden table",
      te: "స్పష్టమైన గాజు హోల్డర్‌లో వెలిగే కొవ్వొత్తి, ఐవరీ నారబట్టపై తెల్ల రోజాలు, మల్లెపువ్వులు, చీకటి మెరుగైన కలపపై రెండు బంగారు ఉంగరాలు",
    },
  },
  /* THE MUSLIM SET IS ONE FRAME, pending a second. A plate of dates is the one unambiguous marker
     on the site: hennaed hands and bangles cross all three communities in Telangana, and an
     emerald-and-gold hall is shorthand rather than a community. Do not pad this set with either. */
  "first-muslim": {
    src: "/editorial/scenes/first-muslim-wide.webp",
    srcPhone: "/editorial/scenes/first-muslim-tall.webp",
    width: 1800,
    height: 771,
    faith: "Muslim",
    alt: {
      en: "A small brass plate of dates, a blank folded document, a brass rose-water sprinkler and white jasmine on an ivory cloth, on a dark polished wooden table",
      te: "ఇత్తడి ప్లేటులో ఖర్జూరాలు, మడిచిన ఖాళీ కాగితం, ఇత్తడి గులాబీ నీటి చిమ్మిక, ఐవరీ బట్టపై మల్లెపువ్వులు",
    },
  },
  "search-families": {    src: "/editorial/scenes/search-families.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "Two Telugu families talking over tea in a living room",
      te: "టీ తాగుతూ మాట్లాడుతున్న రెండు తెలుగు కుటుంబాలు",
    },
  },
  "stories-reception": {
    src: "/editorial/scenes/stories-reception.webp",
    width: 1600,
    height: 900,
    faith: "Hindu",
    alt: {
      en: "A wedding reception hall in the evening, decorated stage, guests out of focus",
      te: "సాయంత్రం అలంకరించిన పెళ్లి రిసెప్షన్ హాల్, వేదిక",
    },
  },
  "blog-church-wide": {
    src: "/editorial/scenes/blog-church-wide.webp",
    width: 1800,
    height: 771,
    faith: "Christian",
    alt: {
      en: "A church aisle lined with flowers, the couple small at the altar",
      te: "పూలతో అలంకరించిన చర్చి నడవ, బలిపీఠం దగ్గర వధూవరులు",
    },
  },
  "blog-article-lunch": {
    src: "/editorial/scenes/blog-article-lunch.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "A wedding lunch served on banana leaves, guests' hands",
      te: "అరటి ఆకులపై వడ్డించిన పెళ్లి భోజనం",
    },
  },
  "vendors-nikah-hall": {
    src: "/editorial/scenes/vendors-nikah-hall.webp",
    width: 1800,
    height: 771,
    faith: "Muslim",
    alt: {
      en: "A banquet hall decorated in emerald and gold with white flowers before a nikah",
      te: "నికాహ్ కోసం పచ్చని రంగులతో అలంకరించిన బ్యాంకెట్ హాల్",
    },
  },
  "register-haldi": {
    src: "/editorial/scenes/register-haldi.webp",
    width: 1100,
    height: 825,
    faith: "Hindu",
    alt: {
      en: "Turmeric being applied at a haldi ceremony, bangles and marigold",
      te: "పసుపు కార్యక్రమంలో పసుపు రాస్తున్న చేతులు, గాజులు, బంతిపువ్వులు",
    },
  },
  "register-mehndi": {
    src: "/editorial/scenes/register-mehndi.webp",
    width: 1100,
    height: 825,
    faith: "Hindu",
    alt: {
      en: "Mehndi being drawn on a bride's palm",
      te: "వధువు అరచేతిపై గోరింటాకు",
    },
  },
  "register-jewellery": {
    src: "/editorial/scenes/register-jewellery.webp",
    width: 1100,
    height: 825,
    faith: "Hindu",
    alt: {
      en: "Bridal gold temple jewellery and jasmine on red silk",
      te: "ఎరుపు పట్టుపై బంగారు దేవాలయ నగలు, మల్లెపువ్వులు",
    },
  },
  "register-garland": {
    src: "/editorial/scenes/register-garland.webp",
    width: 1100,
    height: 825,
    faith: "Hindu",
    alt: {
      en: "The couple seated at the mandapam with jasmine garlands, seen from the side",
      te: "మండపంలో మల్లెపువ్వుల హారంతో కూర్చున్న వధూవరులు",
    },
  },
  "compare-tea": {
    src: "/editorial/scenes/compare-tea.webp",
    width: 1100,
    height: 825,
    faith: "All",
    alt: {
      en: "Tea and sweets on a lace tablecloth in a family home",
      te: "ఇంట్లో లేస్ టేబుల్ క్లాత్‌పై టీ, మిఠాయిలు",
    },
  },
  "detail-requests": {
    src: "/editorial/scenes/detail-requests.webp",
    /** Phone crop: the card stack centred, so the band's narrow crop keeps the subject. */
    srcPhone: "/editorial/scenes/detail-requests-phone.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "A stack of blank ivory invitation cards with a pen and a length of gold thread on dark polished wood",
      te: "చీకటి మెరుగైన కలపపై ఖాళీ ఐవరీ ఆహ్వాన కార్డుల కట్ట, పెన్, బంగారు దారం",
    },
  },
  "detail-shortlist": {
    src: "/editorial/scenes/detail-shortlist.webp",
    /** Phone crop: all three silks inside the band's narrow crop, which the wide frame loses. */
    srcPhone: "/editorial/scenes/detail-shortlist-phone.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "Three folded silks in ivory, emerald and violet on dark polished wood, with loose jasmine",
      te: "గాఢమైన చెక్కపై ఐవరీ, పచ్చ, ఊదా రంగు మడిచిన పట్టు చీరలు, మల్లెపువ్వులు",
    },
  },
  "detail-saved": {
    src: "/editorial/scenes/detail-saved.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "A pale ivory keepsake box on folded linen with a blank note, jasmine and a length of gold thread on dark polished wood",
      te: "చీకటి మెరుగైన కలపపై మడిచిన నారబట్టపై లేత ఐవరీ పెట్టె, ఖాళీ కాగితం, మల్లెపువ్వులు, బంగారు దారం",
    },
  },
  "detail-pricing": {
    src: "/editorial/scenes/detail-pricing.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "Two plain ivory envelopes with a blank card, jasmine and gold thread on dark polished wood",
      te: "చీకటి మెరుగైన కలపపై రెండు ఐవరీ కవర్లు, ఖాళీ కార్డు, మల్లెపువ్వులు, బంగారు దారం",
    },
  },
  "detail-safety": {
    src: "/editorial/scenes/detail-safety.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "A hand-tied posy of white roses and jasmine bound with gold thread on dark polished wood",
      te: "చీకటి మెరుగైన కలపపై బంగారు దారంతో కట్టిన తెల్ల రోజా, మల్లెపువ్వుల చిన్న కట్ట",
    },
  },
};

/** The home hero: one full-bleed scene, behind the copy. */
export const HOME_HERO_SCENE: WeddingSceneKey = "home-cinema";

/** The three communities, one card each, on the home page only. */
export const HOME_HERO_SCENES: WeddingSceneKey[] = ["band-hindu", "band-christian", "band-muslim"];

/** The home editorial note ("a good introduction starts with a conversation"). */
export const HOME_NOTE_SCENE: WeddingSceneKey = "home-note-pelli-choopulu";

/** One scene per registration step, in step order.
 *  `register-jewellery` was removed on 2026-12-26: its frame carries a goddess pendant and deity
 *  figures on the waist belt, so it must not be served to any community. The file stays in the
 *  repo and in the scene map, and its provenance record says why it is retired. */
export const REGISTER_STEP_SCENES: WeddingSceneKey[] = [
  "register-haldi",
  "register-mehndi",
  "register-garland",
];

/**
 * Neutral scene for a page that has not picked one: no ritual object, suits every community.
 * It must never also be a named page's scene, or the default becomes a repeat.
 */
export const DEFAULT_HERO_SCENE: WeddingSceneKey = "neutral-hero";

/**
 * The frame a signed-in member sees on their own account surfaces: matches, requests, shortlist,
 * saved searches, safety.
 *
 * These pages were serving frames tagged "All" that read Hindu on the pixels, so a Muslim member's
 * matches page showed a mandapam. Retagging would have fixed the inventory and nothing a member
 * sees, so the tag did not move; the frame served does. A member who has declared Christian or
 * Muslim gets that community's first frame, and everyone else, including a member whose session
 * could not be read, gets the page's own neutral frame.
 *
 * The community pairs are the one deliberate exception to one-scene-per-page: a declared member
 * sees the same community frame on each of their own surfaces, because there is one frame per
 * community until a second exists. That is stated in the manifest at the top of this file rather
 * than left for the next reader to discover.
 */
export function memberScene(faith: string | null | undefined, fallback: WeddingSceneKey): WeddingSceneKey {
  const declared = String(faith ?? "").trim().toLowerCase();
  if (declared === "christian") return "first-christian-unity";
  if (declared === "muslim") return "first-muslim";
  return fallback;
}

export function sceneAlt(key: WeddingSceneKey, telugu: boolean): string {
  const scene = WEDDING_SCENES[key];
  return telugu ? scene.alt.te : scene.alt.en;
}
