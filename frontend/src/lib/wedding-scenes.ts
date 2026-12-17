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
 */

export type WeddingSceneKey =
  | "home-cinema"
  | "home-cinema-mobile"
  | "home-note-pelli-choopulu"
  | "member-stage-neutral"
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
   * A smaller cut of the same scene for phones, when the frame is drawn small enough that the
   * full file would be wasted bytes.
   */
  srcPhone?: string;
  /**
   * A smaller cut for the tablet/desktop frame, when the scene is drawn large but the original
   * file is far wider than the box.
   */
  srcTablet?: string;
  /**
   * A silent camera-move loop cut from this scene, for the one page that wants motion. The
   * still above stays the poster, so nothing flashes and the page is complete without the clip.
   */
  motion?: { wide: string; tall: string };
};

export const WEDDING_SCENES: Record<WeddingSceneKey, WeddingScene> = {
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
    srcPhone: "/editorial/scenes/home-note-pelli-choopulu-480.webp",
    width: 960,
    height: 720,
    faith: "Hindu",
    alt: {
      en: "A first meeting: the bride seated with a brass tray, her family seated opposite",
      te: "మొదటి పరిచయం: ఇత్తడి ట్రేతో కూర్చున్న వధువు, ఎదురుగా కూర్చున్న ఆమె కుటుంబం",
    },
  },
  "member-stage-neutral": {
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
    src: "/editorial/scenes/muhurtham-homam-720.webp",
    srcPhone: "/editorial/scenes/muhurtham-homam-480.webp",
    width: 1600,
    height: 900,
    faith: "Hindu",
    alt: {
      en: "A priest offering ghee at the wedding homam, the couple's hands joined over a coconut",
      te: "హోమంలో నెయ్యి సమర్పిస్తున్న పురోహితుడు, కొబ్బరికాయపై వధూవరుల చేతులు",
    },
  },
  "porutham-jathakam": {
    src: "/editorial/scenes/porutham-jathakam-720.webp",
    srcPhone: "/editorial/scenes/porutham-jathakam-480.webp",
    width: 1600,
    height: 900,
    faith: "Hindu",
    alt: {
      en: "Two families reading a palm-leaf horoscope together over a brass plate",
      te: "ఇత్తడి పళ్లెంపై తాటాకు జాతకం చూస్తున్న రెండు కుటుంబాలు",
    },
  },
  "band-hindu": {
    src: "/editorial/scenes/band-hindu-720.webp",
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
    src: "/editorial/scenes/band-christian-480.webp",
    srcPhone: "/editorial/scenes/band-christian-360.webp",
    width: 1100,
    height: 825,
    faith: "Christian",
    alt: {
      en: "A bride's hands holding a white rose and jasmine bouquet inside a church, stained glass behind",
      te: "చర్చిలో తెల్ల రోజా, మల్లెపువ్వుల బొకే పట్టుకున్న వధువు చేతులు",
    },
  },
  "band-muslim": {
    src: "/editorial/scenes/band-muslim-480.webp",
    srcPhone: "/editorial/scenes/band-muslim-360.webp",
    width: 1100,
    height: 825,
    faith: "Muslim",
    alt: {
      en: "A bride's hennaed hands and gold bangles resting on emerald silk",
      te: "పచ్చని పట్టుపై గోరింటాకు చేతులు, బంగారు గాజులు",
    },
  },
  "search-families": {
    src: "/editorial/scenes/search-families.webp",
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
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "Betel leaves, turmeric and a small brass box on red silk",
      te: "ఎరుపు పట్టుపై తమలపాకులు, పసుపు, ఇత్తడి పెట్టె",
    },
  },
  "detail-shortlist": {
    src: "/editorial/scenes/detail-shortlist.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "Folded wedding silks with a string of jasmine",
      te: "మల్లెపూల దారంతో మడిచిన పెళ్లి పట్టు చీరలు",
    },
  },
  "detail-saved": {
    src: "/editorial/scenes/detail-saved.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "Gold bangles and jasmine on a velvet tray",
      te: "వెల్వెట్ ట్రేపై బంగారు గాజులు, మల్లెపువ్వులు",
    },
  },
  "detail-pricing": {
    src: "/editorial/scenes/detail-pricing.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "A plate of sweets between two lit brass lamps",
      te: "రెండు వెలిగే ఇత్తడి దీపాల మధ్య మిఠాయిల ప్లేటు",
    },
  },
  "detail-safety": {
    src: "/editorial/scenes/detail-safety.webp",
    width: 1600,
    height: 900,
    faith: "All",
    alt: {
      en: "A brass box tied with gold thread beside a lamp",
      te: "దీపం పక్కన బంగారు దారంతో కట్టిన ఇత్తడి పెట్టె",
    },
  },
};

/** The home hero: one full-bleed scene, behind the copy. */
export const HOME_HERO_SCENE: WeddingSceneKey = "home-cinema";

/**
 * The home band leads with Hindu and lets it change: one large frame that cycles through three
 * Hindu wedding scenes, then one smaller card each for the Christian and Muslim weddings. A
 * visitor sees four weddings on the page and every community still sees itself on the first
 * screen. Hindu leading is a hierarchy of scale and repetition, never the removal of the others.
 */
export const HINDU_CYCLE_SCENES: WeddingSceneKey[] = ["band-hindu", "muhurtham-homam", "porutham-jathakam"];

/** The two smaller cards beside the Hindu frame, in display order. */
export const HOME_BAND_SIDE_SCENES: WeddingSceneKey[] = ["band-christian", "band-muslim"];

/** Every scene the home band can show, for tests and for the manifest. */
export const HOME_HERO_SCENES: WeddingSceneKey[] = [...HINDU_CYCLE_SCENES, ...HOME_BAND_SIDE_SCENES];

/** The home editorial note ("a good introduction starts with a conversation"). */
export const HOME_NOTE_SCENE: WeddingSceneKey = "home-note-pelli-choopulu";

/** One scene per registration step, in step order. */
export const REGISTER_STEP_SCENES: WeddingSceneKey[] = [
  "register-haldi",
  "register-mehndi",
  "register-jewellery",
  "register-garland",
];

/**
 * Neutral scene for a page that has not picked one: no ritual object, suits every community.
 * It must never also be a named page's scene, or the default becomes a repeat.
 */
export const DEFAULT_HERO_SCENE: WeddingSceneKey = "member-stage-neutral";

export function sceneAlt(key: WeddingSceneKey, telugu: boolean): string {
  const scene = WEDDING_SCENES[key];
  return telugu ? scene.alt.te : scene.alt.en;
}
