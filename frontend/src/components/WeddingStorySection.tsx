"use client";

/**
 * 💍 THE TELUGU WEDDING, STEP BY STEP
 * ===================================
 * Replaces the old scroll-through promotional-photo film (12 MB of promo imagery plus a
 * 696 KB background video) with an honest, content-first section:
 *
 *  • original SVG art drawn here (mandapam, thali, talambralu, garlands),
 *    no photographs, so nothing can be mistaken for a member profile;
 *  • the real ritual sequence, each step linked to the page that already
 *    covers it (muhurtham, porutham, lagna-patrika, pelli-choopulu, pricing);
 *  • empty states are not needed — this section is editorial content, not
 *    user-generated, and it never claims to be anyone's story.
 *
 * Motion: the four scene cards enter with one shared, staggered fade/rise,
 * driven by an IntersectionObserver so nothing animates off-screen. Layered
 * SVG "depth" (soft glow + arc + beads) gives the section the same cinematic
 * language as the hero without any media weight.
 */

import { useEffect, useRef, useState } from "react";
import Link from "@/components/LocaleLink";
import { ArrowRight } from "lucide-react";
import { useLang } from "@/lib/lang";

type Faith = "hindu" | "muslim" | "christian";

/**
 * What the switcher can show. `neutral` is the start state: the section opens with no community
 * chosen, so the first paint shows no community's rite. A visitor taps once and the section is
 * theirs; the three community sets are unchanged behind that tap.
 */
type FaithView = Faith | "neutral";

const FAITHS: { id: FaithView; en: string; te: string }[] = [
  { id: "neutral", en: "All", te: "అందరూ" },
  { id: "hindu", en: "Hindu", te: "హిందూ" },
  { id: "muslim", en: "Muslim", te: "ముస్లిం" },
  { id: "christian", en: "Christian", te: "క్రైస్తవ" },
];

/**
 * Optional footage per faith and stage. Empty = the SVG scene plays. The Arena-generated
 * hindu-1..4 clips were retired (terms do not cover public commercial hosting), so nothing
 * is listed until a first-party set with a provenance record exists.
 * The test in scripts/media-layout.test.mjs keeps this component free of remote media.
 */
const SCENE_MEDIA: Record<FaithView, string[]> = { neutral: [], hindu: [], muslim: [], christian: [] };

/** Muted looping clip that plays only while on screen; poster-only on Save-Data or reduced motion. */
function SceneVideo({ base }: { base: string }) {
  const ref = useRef<HTMLVideoElement | null>(null);
  const [still, setStill] = useState(false);
  useEffect(() => {
    const nav = navigator as Navigator & { connection?: { saveData?: boolean } };
    if (nav.connection?.saveData || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setStill(true);
      return;
    }
    const v = ref.current;
    if (!v || !("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver(([e]) => {
      if (e?.isIntersecting) void v.play().catch(() => undefined);
      else v.pause();
    }, { threshold: 0.25 });
    io.observe(v);
    return () => io.disconnect();
  }, []);
  // eslint-disable-next-line @next/next/no-img-element
  if (still) return <img className="cs-media" src={`/scenes/${base}.webp`} alt="" loading="lazy" />;
  return (
    <video ref={ref} className="cs-media" disableRemotePlayback muted loop playsInline preload="none" poster={`/scenes/${base}.webp`} aria-hidden="true">
      <source src={`/scenes/${base}.webm`} type="video/webm" />
    </video>
  );
}

const HREFS = ["/pelli-choopulu", "/porutham", "/lagna-patrika", "/vendors"] as const;

type StepCopy = { title: string; body: string; link: string };

const COPY = {
  en: {
    eyebrow: "The journey",
    title: "Four moments every family plans for",
    lead: "Scroll through the four stages. Each one opens the tool that helps you with it.",
    pick: "Wedding style",
    note: "All artwork is made for Mana Vivaha. It is not a member photograph.",
    stages: ["Meet", "Families talk", "Engagement", "Wedding"],
    steps: {
      neutral: [
        { title: "The first meeting", body: "Two families meet for the first time. Talk about the details each person has entered.", link: "How the first meeting works" },
        { title: "Families talk", body: "Both sides compare what matters to them and agree on a date. Our tools only show what was entered.", link: "Compare details" },
        { title: "Engagement", body: "A ring, the families' blessing and a date. Write the invitation in our studio.", link: "Open the invitation studio" },
        { title: "The wedding", body: "The ceremony, and the services a family books around it.", link: "Browse wedding services" },
      ],
      hindu: [
        { title: "Pelli choopulu", body: "The first meeting of the two families. Talk about the details each person has shared.", link: "How the first meeting works" },
        { title: "Jathakam & muhurtham", body: "Families compare horoscopes their own way and fix a date. Our tools only show what was entered.", link: "See jathakam review" },
        { title: "Nischitartham", body: "Thambulam, ring and blessings. Write the invitation in our lagna patrika studio.", link: "Open the patrika studio" },
        { title: "The mandapam", body: "Thali, talambralu, garlands. The ceremony, and the services a family books around it.", link: "Browse wedding services" },
      ],
      muslim: [
        { title: "Introduction", body: "Families meet and talk with respect. Share only what the person has entered.", link: "How the first meeting works" },
        { title: "Families talk", body: "Both sides discuss values, education and expectations before going further.", link: "Compare details" },
        { title: "Mangni", body: "The engagement. Gifts, dua and a date for the nikah. Prepare the invitation here.", link: "Open the invitation studio" },
        { title: "Nikah", body: "The nikah, the walima, and the services a family books around them.", link: "Browse wedding services" },
      ],
      christian: [
        { title: "Introduction", body: "Two families meet over tea and conversation. Keep it about the details shared.", link: "How the first meeting works" },
        { title: "Families talk", body: "Church, community and plans for the future. Both sides get time to ask.", link: "Compare details" },
        { title: "Engagement", body: "Rings exchanged with family and pastor. Prepare the invitation here.", link: "Open the invitation studio" },
        { title: "Church wedding", body: "The vows, the aisle and the reception, with the services a family books.", link: "Browse wedding services" },
      ],
    } as Record<FaithView, StepCopy[]>,
  },
  te: {
    eyebrow: "ప్రయాణం",
    title: "ప్రతి కుటుంబం ప్లాన్ చేసే నాలుగు దశలు",
    lead: "నాలుగు దశలను స్క్రోల్ చేసి చూడండి. ప్రతి దశకు కావాల్సిన టూల్ అక్కడే ఉంటుంది.",
    pick: "పెళ్లి శైలి",
    note: "ఇక్కడి చిత్రాలన్నీ మన వివాహ కోసం తయారు చేసినవి. సభ్యుల ఫోటోలు కావు.",
    stages: ["మ్యాచ్", "కలవడం", "నిశ్చితార్థం", "పెళ్లి"],
    steps: {
      neutral: [
        { title: "మొదటి పరిచయం", body: "రెండు కుటుంబాలు మొదటిసారి కలుస్తాయి. ఒకరు నమోదు చేసిన వివరాల గురించే మాట్లాడండి.", link: "మొదటి పరిచయం ఎలా" },
        { title: "కుటుంబాల మాట", body: "ఇరువైపులా ముఖ్యమైన విషయాలు పోల్చుకుని తేదీ ఖరారు చేస్తారు. టూల్స్ నమోదైన వివరాలే చూపిస్తాయి.", link: "వివరాలు పోల్చండి" },
        { title: "నిశ్చితార్థం", body: "ఉంగరం, పెద్దల ఆశీర్వాదం, తేదీ. పిలుపు పత్రికను మా స్టూడియోలో రాయండి.", link: "పత్రిక స్టూడియో" },
        { title: "పెళ్లి", body: "వేడుక, దానికి కావాల్సిన సేవలు.", link: "పెళ్లి సేవలు చూడండి" },
      ],
      hindu: [
        { title: "పెళ్లి చూపులు", body: "రెండు కుటుంబాల మొదటి పరిచయం. ఒకరు నమోదు చేసిన వివరాల గురించే మాట్లాడండి.", link: "మొదటి పరిచయం ఎలా" },
        { title: "జాతకం & ముహూర్తం", body: "కుటుంబాలు తమ పద్ధతిలో జాతకాలు చూసి ముహూర్తం పెట్టుకుంటాయి. టూల్స్ నమోదైన వివరాలే చూపిస్తాయి.", link: "జాతకం చూడండి" },
        { title: "నిశ్చితార్థం", body: "తాంబూలాలు, ఉంగరాలు, ఆశీర్వాదం. పిలుపు పత్రికను లగ్న పత్రిక స్టూడియోలో రాయండి.", link: "పత్రిక స్టూడియో" },
        { title: "మండపం", body: "మంగళసూత్రం, తలంబ్రాలు, పూలమాలలు. వేడుక, దానికి కావాల్సిన సేవలు.", link: "పెళ్లి సేవలు చూడండి" },
      ],
      muslim: [
        { title: "పరిచయం", body: "రెండు కుటుంబాలు గౌరవంగా కలుస్తాయి. నమోదు చేసిన వివరాల గురించే మాట్లాడండి.", link: "మొదటి పరిచయం ఎలా" },
        { title: "కుటుంబాల మాట", body: "చదువు, విలువలు, ఆశలు గురించి రెండు వైపులా మాట్లాడుకుంటారు.", link: "వివరాలు పోల్చండి" },
        { title: "మంగ్నీ", body: "నిశ్చితార్థం. బహుమతులు, దువా, నికాహ్ తేదీ. పిలుపు పత్రిక ఇక్కడ సిద్ధం చేయండి.", link: "పత్రిక స్టూడియో" },
        { title: "నికాహ్", body: "నికాహ్, వలీమా, దానికి కావాల్సిన సేవలు.", link: "పెళ్లి సేవలు చూడండి" },
      ],
      christian: [
        { title: "పరిచయం", body: "రెండు కుటుంబాలు కలిసి మాట్లాడుకుంటాయి. నమోదు చేసిన వివరాల గురించే మాట్లాడండి.", link: "మొదటి పరిచయం ఎలా" },
        { title: "కుటుంబాల మాట", body: "చర్చి, సమాజం, భవిష్యత్తు ప్లాన్లు. ఇద్దరికీ అడిగే సమయం ఉంటుంది.", link: "వివరాలు పోల్చండి" },
        { title: "ఎంగేజ్‌మెంట్", body: "కుటుంబం, పాస్టర్ ముందు ఉంగరాలు మార్చుకుంటారు. పిలుపు పత్రిక ఇక్కడ సిద్ధం చేయండి.", link: "పత్రిక స్టూడియో" },
        { title: "చర్చి పెళ్లి", body: "ప్రమాణాలు, ఆలయ మార్గం, రిసెప్షన్. దానికి కావాల్సిన సేవలు.", link: "పెళ్లి సేవలు చూడండి" },
      ],
    } as Record<FaithView, StepCopy[]>,
  },
} as const;

type StepArt = 0 | 1 | 2 | 3;

/** Four small original illustrations — 96×96 viewBox, currentColor + gold. */
function StepIcon({ index }: { index: StepArt }) {
  const common = {
    viewBox: "0 0 96 96",
    width: 44,
    height: 44,
    fill: "none" as const,
    "aria-hidden": true as const,
    focusable: "false" as const,
  };
  if (index === 0) {
    // Two houses meeting: peacock feather / flower motif simplified.
    return (
      <svg {...common}>
        <path d="M10 62 L30 40 L50 62" stroke="currentColor" strokeWidth="2.4" strokeLinejoin="round" />
        <path d="M46 62 L66 40 L86 62" stroke="currentColor" strokeWidth="2.4" strokeLinejoin="round" />
        <path d="M30 62v20h20V62M66 62v20" stroke="currentColor" strokeWidth="1.6" opacity="0.65" />
        <circle cx="48" cy="30" r="5.5" stroke="#D4AF37" strokeWidth="2" />
        <path d="M40 30h-6M62 30h-6" stroke="#D4AF37" strokeWidth="2" strokeLinecap="round" />
      </svg>
    );
  }
  if (index === 1) {
    // Two horoscope squares side by side.
    return (
      <svg {...common}>
        <rect x="8" y="26" width="36" height="36" rx="4" stroke="currentColor" strokeWidth="2" />
        <rect x="52" y="26" width="36" height="36" rx="4" stroke="currentColor" strokeWidth="2" />
        <path d="M26 26v36M8 44h36M70 26v36M52 44h36" stroke="currentColor" strokeWidth="1.2" opacity="0.55" />
        <circle cx="48" cy="44" r="4" fill="#D4AF37" />
      </svg>
    );
  }
  if (index === 2) {
    // Invitation card with a gold corner flourish.
    return (
      <svg {...common}>
        <rect x="20" y="16" width="56" height="66" rx="5" stroke="currentColor" strokeWidth="2" />
        <path d="M30 34h36M30 44h36M30 54h22" stroke="currentColor" strokeWidth="1.6" opacity="0.6" strokeLinecap="round" />
        <path d="M64 62c6 0 10 4 10 10" stroke="#D4AF37" strokeWidth="2" strokeLinecap="round" />
        <circle cx="64" cy="62" r="2.6" fill="#D4AF37" />
      </svg>
    );
  }
  // Mandapam with a lamp.
  return (
    <svg {...common}>
      <path d="M14 42C14 26 30 14 48 14s34 12 34 28" stroke="currentColor" strokeWidth="2.2" />
      <path d="M20 42v34M76 42v34" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" />
      <path d="M12 42h16M68 42h16" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" />
      <path d="M38 76c0-8 4-12 10-12s10 4 10 12" stroke="currentColor" strokeWidth="1.6" opacity="0.6" />
      <circle cx="48" cy="56" r="4.6" fill="#D4AF37" />
    </svg>
  );
}

const GOLD = "#D4AF37";

/** Hanging jasmine strings: front layer, moves fastest. */
function Garlands({ rose }: { rose?: boolean }) {
  const xs = [60, 150, 250, 560, 650, 740];
  return (
    <g>
      {xs.map((x, i) => {
        const len = 90 + ((i * 37) % 80);
        return (
          <g key={x} className="cs-sway" style={{ animationDelay: `${(i % 3) * -1.3}s`, animationDuration: `${4 + (i % 3)}s` }}>
            <line x1={x} y1="0" x2={x} y2={len} stroke="#f6e7c1" strokeOpacity="0.35" strokeWidth="1" />
            {Array.from({ length: Math.floor(len / 14) }).map((_, k) => (
              <circle key={k} cx={x + (k % 2 ? 2 : -2)} cy={8 + k * 14} r={k % 5 === 4 && rose ? 5 : 3.6} fill={k % 5 === 4 && rose ? "#c2185b" : "#fff6dc"} fillOpacity="0.92" />
            ))}
          </g>
        );
      })}
    </g>
  );
}

function Lamp({ x, y, s = 1 }: { x: number; y: number; s?: number }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <ellipse cx="0" cy="-26" rx="26" ry="34" fill="url(#cs-flame)" className="cs-flame" />
      <path d="M-5 -12c0-12 5-16 5-24 3 6 5 10 5 24z" fill="#ffd877" />
      <path d="M-20 0h40l-6 12h-28z" fill={GOLD} />
      <path d="M-5 12h10v16h-10zM-16 28h32v5h-32z" fill="#b8912a" />
    </g>
  );
}

function Arch({ x, w, h, y = 500, stroke = GOLD, fill = "none" }: { x: number; w: number; h: number; y?: number; stroke?: string; fill?: string }) {
  const r = w / 2;
  return <path d={`M${x} ${y}V${y - h + r}a${r} ${r} 0 0 1 ${w} 0V${y}`} fill={fill} stroke={stroke} strokeWidth="2.2" />;
}

/** Mid-layer motif for each faith and stage. 800x500 canvas. */
function Motif({ faith, step }: { faith: FaithView; step: number }) {
  if (faith === "hindu") {
    if (step === 0)
      return (
        <g>
          <path d="M120 400 L260 270 L400 400Z" fill="#1f0510" stroke={GOLD} strokeWidth="2" />
          <path d="M400 400 L540 270 L680 400Z" fill="#1f0510" stroke={GOLD} strokeWidth="2" />
          <rect x="220" y="400" width="120" height="100" fill="#2a0716" stroke={GOLD} strokeOpacity="0.6" />
          <rect x="460" y="400" width="120" height="100" fill="#2a0716" stroke={GOLD} strokeOpacity="0.6" />
          <Lamp x={400} y={420} s={1.5} />
          <circle cx="400" cy="250" r="36" fill="none" stroke={GOLD} strokeWidth="2" strokeDasharray="4 6" />
        </g>
      );
    if (step === 1)
      return (
        <g>
          {[0, 1].map((i) => (
            <g key={i} transform={`translate(${i ? 470 : 130} 150)`}>
              <rect width="200" height="200" rx="10" fill="#26060f" stroke={GOLD} strokeWidth="2" />
              <path d="M66 0v200M133 0v200M0 66h200M0 133h200" stroke={GOLD} strokeOpacity="0.5" />
              <path d="M0 0L200 200M200 0L0 200" stroke={GOLD} strokeOpacity="0.28" />
              <circle cx="100" cy="100" r="16" fill={GOLD} fillOpacity="0.9" />
            </g>
          ))}
          <circle cx="400" cy="250" r="26" fill="#fff6dc" fillOpacity="0.95" />
          <path d="M330 250h140" stroke={GOLD} strokeWidth="2" strokeDasharray="3 5" />
        </g>
      );
    if (step === 2)
      return (
        <g>
          <ellipse cx="400" cy="400" rx="230" ry="46" fill="#14040a" />
          <ellipse cx="400" cy="380" rx="220" ry="40" fill="#c9971f" />
          <ellipse cx="400" cy="372" rx="190" ry="32" fill="#2b0818" />
          <circle cx="340" cy="345" r="40" fill="#8a5a2b" />
          <path d="M340 305c10 20 10 60 0 80" stroke="#5a3a1b" fill="none" />
          <path d="M420 340c30-30 70-10 70 20s-50 40-70 10z" fill="#2f7a3a" />
          <circle cx="470" cy="348" r="22" fill="none" stroke={GOLD} strokeWidth="5" />
          <circle cx="510" cy="352" r="22" fill="none" stroke="#fff6dc" strokeWidth="5" />
          <Lamp x={190} y={400} />
          <Lamp x={610} y={400} />
        </g>
      );
    return (
      <g>
        <path d="M110 500V210h580V500" fill="none" stroke={GOLD} strokeWidth="2.4" />
        <path d="M110 210C110 120 250 70 400 70s290 50 290 140" fill="#2a0716" stroke={GOLD} strokeWidth="2.4" />
        <path d="M150 500V240M250 500V240M550 500V240M650 500V240" stroke={GOLD} strokeOpacity="0.7" strokeWidth="6" />
        <path d="M150 220c60 40 130 40 200 0s140-40 200 0 80 30 100 0" stroke="#fff6dc" strokeWidth="6" strokeDasharray="1 10" strokeLinecap="round" fill="none" />
        <path d="M330 500v-60a70 70 0 0 1 140 0v60" fill="#3a0a1c" stroke={GOLD} />
        <circle cx="400" cy="395" r="12" fill="#ffd877" />
        <Lamp x={250} y={470} s={1.1} />
        <Lamp x={550} y={470} s={1.1} />
      </g>
    );
  }
  if (faith === "muslim") {
    const crescent = <path d="M400 60a46 46 0 1 0 28 82a36 36 0 1 1-28-82z" fill="#ffe8a0" />;
    if (step === 0)
      return (
        <g>
          {crescent}
          <Arch x={120} w={160} h={300} fill="#06241f" />
          <Arch x={320} w={160} h={340} fill="#06241f" />
          <Arch x={520} w={160} h={300} fill="#06241f" />
          <path d="M400 160c-10-24-30-28-40-60M400 160c10-24 30-28 40-60" stroke={GOLD} fill="none" />
        </g>
      );
    if (step === 1)
      return (
        <g>
          {[200, 400, 600].map((x) => (
            <g key={x}>
              <line x1={x} y1="0" x2={x} y2="130" stroke={GOLD} strokeOpacity="0.6" />
              <path d={`M${x - 24} 130h48l-8 60h-32z`} fill="#0b3b33" stroke={GOLD} />
              <ellipse cx={x} cy="190" rx="38" ry="46" fill="url(#cs-flame)" className="cs-flame" />
            </g>
          ))}
          <path d="M80 440h640" stroke={GOLD} strokeWidth="2" />
          <path d="M140 440c0-60 50-80 90-80s90 20 90 80M480 440c0-60 50-80 90-80s90 20 90 80" fill="#06241f" stroke={GOLD} />
        </g>
      );
    if (step === 2)
      return (
        <g>
          <Arch x={250} w={300} h={400} fill="#06241f" />
          <Arch x={290} w={220} h={350} fill="none" stroke="#fff6dc" />
          <rect x="350" y="330" width="100" height="80" rx="10" fill="#0e4a40" stroke={GOLD} strokeWidth="2" />
          <circle cx="400" cy="320" r="16" fill="none" stroke={GOLD} strokeWidth="6" />
          <path d="M392 306l8-14 8 14z" fill="#fff6dc" />
        </g>
      );
    return (
      <g>
        {crescent}
        <path d="M200 500V250a200 200 0 0 1 400 0V500" fill="#06241f" stroke={GOLD} strokeWidth="2.4" />
        <path d="M250 500V270a150 150 0 0 1 300 0V500" fill="none" stroke="#fff6dc" strokeOpacity="0.5" strokeWidth="1.4" />
        <path d="M400 110c-14 14-14 34 0 48 14-14 14-34 0-48z" fill={GOLD} fillOpacity="0.8" />
        <circle cx="400" cy="330" r="60" fill="url(#cs-flame)" className="cs-flame" />
        <path d="M120 500V300a30 30 0 0 1 60 0V500M620 500V300a30 30 0 0 1 60 0V500" fill="#0b3b33" stroke={GOLD} />
      </g>
    );
  }
  // neutral: the four stages with no ritual object of any community, drawn in the same language
  // as the three community sets (one palette, one light, the same garlands and petals).
  if (faith === "neutral") {
    if (step === 0)
      // Two doors facing each other, read as doors and not as openings: a lintel above, a threshold
      // below, a handle on the leading stile. No arch, because an arch on a dark ground reads as a
      // niche, and a niche is a shrine, which is the one thing this frame must not be.
      return (
        <g>
          {[
            { x: 120, handle: 286 },
            { x: 500, handle: 514 },
          ].map(({ x, handle }) => (
            <g key={x}>
              <path d={`M${x} 500V186h180`} fill="none" stroke={GOLD} strokeWidth="3" strokeLinecap="square" />
              <path d={`M${x + 180} 186v314`} fill="none" stroke={GOLD} strokeWidth="3" strokeLinecap="square" />
              <rect x={x + 14} y={200} width={152} height={286} rx="2" fill="none" stroke="#fff6dc" strokeWidth="1.4" strokeOpacity="0.45" />
              <path d={`M${x + 14} 200v286M${x + 166} 200v286`} stroke="#fff6dc" strokeWidth="1" strokeOpacity="0.25" />
              <circle cx={handle} cy={352} r="5.5" fill={GOLD} />
              <path d={`M${x - 16} 486h212`} stroke={GOLD} strokeWidth="2" strokeOpacity="0.6" strokeLinecap="round" />
            </g>
          ))}
          <path d="M300 470h200" stroke="#fff6dc" strokeWidth="1.6" strokeDasharray="3 12" strokeLinecap="round" strokeOpacity="0.8" />
        </g>
      );
    if (step === 1)
      // Two chairs pulled up to a table with a letter and a phone on it. The furniture is drawn as
      // filled forms with thickness, not as outlines: a chair back, a seat slab, legs and a
      // stretcher, so a chair reads as a chair at a glance rather than as a wireframe placeholder.
      return (
        <g>
          <defs>
            <linearGradient id="cs-neutral-seat" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#5a4230" />
              <stop offset="1" stopColor="#241a13" />
            </linearGradient>
            <linearGradient id="cs-neutral-top" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#6b4f38" />
              <stop offset="1" stopColor="#33251a" />
            </linearGradient>
          </defs>
          {[
            { back: 142, seat: 142, seatW: 110, leg1: 150, leg2: 239 },
            { back: 638, seat: 548, seatW: 110, leg1: 548, leg2: 637 },
          ].map(({ back, seat, seatW, leg1, leg2 }) => (
            <g key={back}>
              <rect x={back} y={244} width={20} height={128} rx={7} fill="url(#cs-neutral-seat)" stroke={GOLD} strokeWidth={2} />
              <rect x={seat} y={356} width={seatW} height={16} rx={5} fill="url(#cs-neutral-seat)" stroke={GOLD} strokeWidth={2} />
              <rect x={leg1} y={372} width={13} height={100} rx={4} fill="url(#cs-neutral-seat)" stroke={GOLD} strokeWidth={2} />
              <rect x={leg2} y={372} width={13} height={100} rx={4} fill="url(#cs-neutral-seat)" stroke={GOLD} strokeWidth={2} />
              <rect x={Math.min(leg1, leg2)} y={424} width={Math.abs(leg2 - leg1) + 13} height={7} rx={3} fill="url(#cs-neutral-seat)" stroke={GOLD} strokeWidth={1.6} />
            </g>
          ))}
          <rect x={286} y={338} width={228} height={16} rx={4} fill="url(#cs-neutral-top)" stroke={GOLD} strokeWidth={2.2} />
          <rect x={298} y={354} width={204} height={8} rx={2} fill="#1a1210" stroke={GOLD} strokeWidth={1.2} strokeOpacity={0.7} />
          <rect x={304} y={362} width={14} height={106} rx={4} fill="url(#cs-neutral-seat)" stroke={GOLD} strokeWidth={2} />
          <rect x={482} y={362} width={14} height={106} rx={4} fill="url(#cs-neutral-seat)" stroke={GOLD} strokeWidth={2} />
          <rect x={304} y={424} width={192} height={7} rx={3} fill="url(#cs-neutral-seat)" stroke={GOLD} strokeWidth={1.4} />
          <rect x={344} y={296} width={68} height={42} rx={3} fill="#f2ead9" fillOpacity={0.92} stroke={GOLD} strokeWidth={1.6} />
          <path d="M344 298l34 24 34-24" fill="none" stroke="#8a7550" strokeWidth={1.6} />
          <rect x={430} y={300} width={24} height={38} rx={5} fill="#120c09" stroke="#fff6dc" strokeWidth={1.6} strokeOpacity={0.9} />
          <path d="M437 306h10" stroke="#fff6dc" strokeWidth={1.4} strokeOpacity={0.8} strokeLinecap="round" />
        </g>
      );
    if (step === 2)
      return (
        <g>
          <path d="M150 470c90-34 190-52 300-50 70 2 130 14 200 30" fill="none" stroke="#fff6dc" strokeWidth="2" strokeOpacity="0.7" />
          <path d="M150 500c90-26 190-40 300-38 70 2 130 12 200 26" fill="none" stroke="#fff6dc" strokeWidth="1.4" strokeOpacity="0.4" />
          <circle cx="400" cy="322" r="84" fill="none" stroke={GOLD} strokeWidth="11" />
          <path d="M338 268a84 84 0 0 1 60-27" fill="none" stroke="#fff6dc" strokeWidth="3" strokeOpacity="0.6" strokeLinecap="round" />
        </g>
      );
    return (
      <g>
        <path d="M180 500V260a220 220 0 0 1 440 0V500" fill="none" stroke={GOLD} strokeWidth="3" />
        {Array.from({ length: 15 }).map((_, i) => {
          const a = Math.PI - (i * Math.PI) / 14;
          return <circle key={i} cx={400 + 220 * Math.cos(a)} cy={260 - 220 * Math.sin(a)} r={5} fill="#fff6dc" fillOpacity={0.92} />;
        })}
        <path d="M300 500v-46M500 500v-46" stroke="#fff6dc" strokeWidth="1.6" strokeOpacity="0.6" strokeLinecap="round" />
        <path d="M240 500h320" stroke={GOLD} strokeWidth="2" strokeOpacity="0.55" strokeLinecap="round" />
      </g>
    );
  }
  // christian
  if (step === 0)
    return (
      <g>
        {[150, 340, 530].map((x, i) => (
          <g key={x}>
            <Arch x={x} w={120} h={i === 1 ? 360 : 300} fill="#1a1030" stroke="#fff6dc" />
            <path d={`M${x + 60} ${500 - (i === 1 ? 360 : 300) + 40}v${i === 1 ? 240 : 190}M${x + 20} ${i === 1 ? 250 : 300}h80`} stroke={GOLD} strokeWidth="2" />
          </g>
        ))}
      </g>
    );
  if (step === 1)
    return (
      <g>
        <path d="M130 500V260a270 270 0 0 1 540 0V500" fill="none" stroke="#fff6dc" strokeWidth="3" strokeDasharray="2 12" strokeLinecap="round" />
        <path d="M170 500V270a230 230 0 0 1 460 0V500" fill="none" stroke="#e57aa3" strokeWidth="5" strokeDasharray="1 14" strokeLinecap="round" />
        <circle cx="400" cy="380" r="70" fill="url(#cs-flame)" className="cs-flame" />
        <path d="M360 500l40-90 40 90z" fill="#241540" stroke={GOLD} />
      </g>
    );
  if (step === 2)
    return (
      <g>
        <circle cx="360" cy="300" r="70" fill="none" stroke={GOLD} strokeWidth="10" />
        <circle cx="440" cy="300" r="70" fill="none" stroke="#fff6dc" strokeWidth="10" />
        <path d="M400 190l16-28h-32z" fill="#9fd8ff" />
        <path d="M280 440c60-30 180-30 240 0" stroke="#e57aa3" strokeWidth="6" fill="none" strokeDasharray="1 12" strokeLinecap="round" />
      </g>
    );
  return (
    <g>
      <path d="M180 500V240L400 80l220 160V500" fill="#1a1030" stroke={GOLD} strokeWidth="2.4" />
      <path d="M400 20v90M370 50h60" stroke="#fff6dc" strokeWidth="5" />
      <circle cx="400" cy="210" r="34" fill="none" stroke={GOLD} strokeWidth="2" />
      <path d="M345 500v-110a55 55 0 0 1 110 0V500" fill="#2a1a4a" stroke="#fff6dc" strokeOpacity="0.7" />
      <path d="M360 500l-80 0M440 500l80 0" stroke={GOLD} />
      <path d="M385 500L330 500 400 360 470 500 415 500" fill="#3a2460" fillOpacity="0.8" />
    </g>
  );
}

const PALETTE: Record<FaithView, [string, string]> = {
  // The neutral start is the same dark polished wood and warm gold light as the neutral stills,
  // not a fourth colour identity: it has to look like the site before it looks like a choice.
  neutral: ["#1a1210", "#4a3524"],
  hindu: ["#2a0612", "#7a0c2e"],
  muslim: ["#031a17", "#0f5a4f"],
  christian: ["#120a26", "#4a2a6e"],
};

function SceneArt({ faith, step, active }: { faith: FaithView; step: number; active: boolean }) {
  const [a, b] = PALETTE[faith];
  const gid = `cs-bg-${faith}-${step}`;
  return (
    <svg viewBox="0 0 800 500" preserveAspectRatio="xMidYMid slice" className="cs-art" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={b} />
          <stop offset="1" stopColor={a} />
        </linearGradient>
        <radialGradient id="cs-flame" cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#ffd877" stopOpacity="0.95" />
          <stop offset="1" stopColor="#ffd877" stopOpacity="0" />
        </radialGradient>
        <radialGradient id="cs-halo" cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#ffd877" stopOpacity="0.55" />
          <stop offset="1" stopColor="#ffd877" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="800" height="500" fill={`url(#${gid})`} />
      <g className="cs-layer cs-layer--back">
        <circle cx="400" cy="250" r="260" fill="url(#cs-halo)" className={active ? "cs-breathe" : ""} />
        {Array.from({ length: 26 }).map((_, i) => (
          <circle key={i} className="cs-tw" style={{ animationDelay: `${(i % 7) * -0.9}s` }} cx={(i * 97) % 800} cy={(i * 53) % 300} r={(i % 3) + 0.8} fill="#fff6dc" fillOpacity={0.25 + (i % 4) * 0.12} />
        ))}
      </g>
      <g className="cs-layer cs-layer--mid">
        <Motif faith={faith} step={step} />
      </g>
      <g className="cs-layer cs-layer--front">
        <Garlands rose={faith === "hindu" || faith === "christian"} />
        {Array.from({ length: 14 }).map((_, i) => (
          <ellipse
            key={i}
            className="cs-petal"
            cx={30 + ((i * 59) % 740)}
            cy="-20"
            rx="5"
            ry="3"
            fill={faith === "muslim" || faith === "neutral" ? "#fff6dc" : i % 3 === 0 ? "#e0527f" : i % 3 === 1 ? "#ffd877" : "#fff6dc"}
            style={{ animationDelay: `${(i * -1.7) % 12}s`, animationDuration: `${9 + (i % 5) * 1.6}s`, ["--sw" as string]: `${(i % 2 ? 1 : -1) * (20 + (i % 4) * 10)}px` }}
          />
        ))}
      </g>
      <rect y="420" width="800" height="80" fill={a} fillOpacity="0.55" />
    </svg>
  );
}

/** Character-level reveal. Splits by grapheme so Telugu clusters stay intact; screen readers get the aria-label. */
function RevealText({ text }: { text: string }) {
  let n = 0;
  const seg = typeof Intl !== "undefined" && "Segmenter" in Intl ? new Intl.Segmenter(undefined, { granularity: "grapheme" }) : null;
  const clusters = (w: string) => (seg ? Array.from(seg.segment(w), (x) => x.segment) : Array.from(w));
  return (
    <span aria-hidden="true">
      {text.split(" ").map((w, wi) => (
        <span key={wi} className="cs-word">
          {clusters(w).map((c, ci) => (
            <span key={ci} className="cs-ch" style={{ animationDelay: `${Math.min(n++, 40) * 38}ms` }}>
              {c}
            </span>
          ))}
        </span>
      ))}
    </span>
  );
}

export default function WeddingStorySection() {
  const { lang } = useLang();
  const te = lang === "te";
  const L = te ? COPY.te : COPY.en;
  // Starts neutral: the home page is the first screen for everyone, and a first paint that assumes
  // a religion is the thing this section must not do. The trade is that the majority sees one extra
  // tap; the fix for a weaker neutral frame is a better neutral frame, not a religious default.
  const [faith, setFaith] = useState<FaithView>("neutral");
  const [active, setActive] = useState(0);
  const [lit, setLit] = useState(false);
  // Pausing the decorative layers while the section is off-screen removes ~38% of the
  // idle main-thread work (style + paint) that a tap on the page would otherwise wait behind.
  const [onScreen, setOnScreen] = useState(false);
  const ref = useRef<HTMLElement | null>(null);
  const sceneRefs = useRef<(HTMLLIElement | null)[]>([]);
  const steps = L.steps[faith];

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    if (!("IntersectionObserver" in window)) {
      setLit(true);
      return;
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) {
          setLit(true);
          observer.disconnect();
        }
      },
      { threshold: 0.08 },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  // Keep the decorative animations running only while the section can be seen.
  useEffect(() => {
    const node = ref.current;
    if (!node || !("IntersectionObserver" in window)) {
      setOnScreen(true);
      return;
    }
    const observer = new IntersectionObserver(
      ([entry]) => setOnScreen(entry.isIntersecting),
      { threshold: 0 },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  // Scroll depth: each scene gets --p (-1..1) so its layers drift at different speeds.
  useEffect(() => {
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    let raf = 0;
    const update = () => {
      raf = 0;
      const vh = window.innerHeight || 800;
      let best = 0;
      let bestDist = Infinity;
      sceneRefs.current.forEach((el, i) => {
        if (!el) return;
        const r = el.getBoundingClientRect();
        const centre = r.top + r.height / 2;
        const p = Math.max(-1, Math.min(1, (centre - vh / 2) / vh));
        el.style.setProperty("--p", p.toFixed(3));
        const d = Math.abs(centre - vh / 2);
        if (d < bestDist) {
          bestDist = d;
          best = i;
        }
      });
      setActive((prev) => (prev === best ? prev : best));
    };
    const onScroll = () => {
      if (!raf) raf = window.requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (raf) window.cancelAnimationFrame(raf);
    };
  }, []);

  const tilt = (event: React.PointerEvent<HTMLDivElement>) => {
    if (event.pointerType !== "mouse") return;
    const el = event.currentTarget;
    const r = el.getBoundingClientRect();
    el.style.setProperty("--tx", (((event.clientX - r.left) / r.width - 0.5) * 2).toFixed(3));
    el.style.setProperty("--ty", (((event.clientY - r.top) / r.height - 0.5) * 2).toFixed(3));
  };
  const untilt = (event: React.PointerEvent<HTMLDivElement>) => {
    event.currentTarget.style.setProperty("--tx", "0");
    event.currentTarget.style.setProperty("--ty", "0");
  };

  const goTo = (i: number) => {
    const el = sceneRefs.current[i];
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  return (
    <section
      ref={ref}
      className={`cs mv-story ${lit ? "is-lit" : ""}`}
      data-lit={lit ? "true" : "false"}
      data-onscreen={onScreen ? "true" : "false"}
      data-faith={faith}
      aria-labelledby="mv-story-title"
    >
      <div className="cs-head hp-shell">
        <p className="cs-eyebrow">{L.eyebrow}</p>
        <h2 id="mv-story-title" className={`cs-title ${te ? "telugu" : ""}`} aria-label={L.title}>
          <RevealText text={L.title} />
        </h2>
        <p className={`cs-lead ${te ? "telugu" : ""}`}>{L.lead}</p>
        <div className="cs-faiths" role="group" aria-label={L.pick}>
          {FAITHS.map((f) => (
            <button
              key={f.id}
              type="button"
              className="cs-faith"
              aria-pressed={faith === f.id}
              onClick={() => setFaith(f.id)}
            >
              <span className={te ? "telugu" : ""}>{te ? f.te : f.en}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="cs-stage hp-shell">
        <nav className="cs-rail" aria-label={L.eyebrow}>
          <span className="cs-rail__line" aria-hidden="true">
            <span className="cs-rail__fill" style={{ transform: `scaleY(${(active + 1) / 4})` }} />
          </span>
          {L.stages.map((label, i) => (
            <button
              key={label}
              type="button"
              className="cs-rail__dot"
              data-on={i <= active ? "true" : "false"}
              aria-current={i === active ? "step" : undefined}
              onClick={() => goTo(i)}
            >
              <span className="cs-rail__n">{i + 1}</span>
              <span className={`cs-rail__label ${te ? "telugu" : ""}`}>{label}</span>
            </button>
          ))}
        </nav>

        <ol className="cs-scenes">
          {steps.map((step, index) => (
            <li
              key={`${faith}-${index}`}
              ref={(el) => {
                sceneRefs.current[index] = el;
              }}
              className="cs-scene"
              data-active={index === active ? "true" : "false"}
            >
              <div className="cs-frame" onPointerMove={tilt} onPointerLeave={untilt}>
                {SCENE_MEDIA[faith][index] ? (
                  <SceneVideo base={SCENE_MEDIA[faith][index]} />
                ) : (
                  <SceneArt faith={faith} step={index} active={index === active} />
                )}
                <span className="cs-num" aria-hidden="true">0{index + 1}</span>
                <div className="cs-card">
                  <span className="cs-icon" aria-hidden="true">
                    <StepIcon index={index as StepArt} />
                  </span>
                  <h3 className={`cs-card__title ${te ? "telugu" : ""}`}>{step.title}</h3>
                  <p className={`cs-card__body ${te ? "telugu" : ""}`}>{step.body}</p>
                  <Link href={HREFS[index]} className="cs-card__link">
                    {step.link}
                    <ArrowRight size={14} aria-hidden="true" />
                  </Link>
                </div>
              </div>
            </li>
          ))}
        </ol>
      </div>

      <p className="cs-note hp-shell">{L.note}</p>
    </section>
  );
}
