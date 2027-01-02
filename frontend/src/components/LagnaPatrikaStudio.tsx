"use client";

import "./wedding-tools-workspace.css";

/**
 * Vedic Lagna Patrika Studio — a bilingual, local-only invitation editor.
 * The visitor's own details are never prefilled with sample people or dates.
 */
import { useRef, useState } from "react";
import { SITE_CONFIG } from "@/lib/site-config";
import { useLang } from "@/lib/lang";
import { Download, Loader2, PencilLine } from "lucide-react";
import { WhatsAppIcon } from "@/components/BrandIcons";
import { wrapCanvasText } from "@/lib/canvas-text";

type LagnaTheme = "gold" | "maroon" | "emerald" | "silk";
type DetailKey =
  | "brideName" | "brideGothram" | "brideNative" | "brideMother" | "brideFather"
  | "groomName" | "groomGothram" | "groomNative" | "groomMother" | "groomFather"
  | "date" | "time" | "lagnam" | "star" | "venue" | "inviter";

type Details = Record<DetailKey, string>;

const THEMES: {
  id: LagnaTheme;
  nameTe: string;
  nameEn: string;
  background: string;
  border: string;
  ink: string;
  accent: string;
  canvasStart: string;
  canvasMiddle: string;
  canvasEnd: string;
}[] = [
  {
    id: "gold", nameTe: "స్వర్ణ పీతాంబరం", nameEn: "Royal Gold",
    background: "bg-gradient-to-b from-[#FFFDF0] via-[#FFF9D6] to-[#FFF3B0]",
    border: "border-[#D4AF37]", ink: "text-[#5C3B00]", accent: "#8A5A00",
    canvasStart: "#FFFDF0", canvasMiddle: "#FFF9D6", canvasEnd: "#FFF3B0",
  },
  {
    id: "maroon", nameTe: "కుంకుమ మెరూన్", nameEn: "Temple Maroon",
    background: "bg-gradient-to-b from-[#FFF5F5] via-[#FFE8E8] to-[#FFD6D6]",
    border: "border-[#800000]", ink: "text-[#600000]", accent: "#800000",
    canvasStart: "#FFF5F5", canvasMiddle: "#FFE8E8", canvasEnd: "#FFD6D6",
  },
  {
    id: "emerald", nameTe: "తిరుమల పట్టు", nameEn: "Emerald Silk",
    background: "bg-gradient-to-b from-[#F2FBF7] via-[#E2F7ED] to-[#C9EFE0]",
    border: "border-[#0F5A47]", ink: "text-[#063B2E]", accent: "#0F5A47",
    canvasStart: "#F2FBF7", canvasMiddle: "#E2F7ED", canvasEnd: "#C9EFE0",
  },
  {
    id: "silk", nameTe: "రాయలసీమ కల్యాణం", nameEn: "Classic Silk",
    background: "bg-gradient-to-b from-[#FAF5FF] via-[#F3E8FF] to-[#E9D5FF]",
    border: "border-[#6B21A8]", ink: "text-[#4C1D95]", accent: "#6B21A8",
    canvasStart: "#FAF5FF", canvasMiddle: "#F3E8FF", canvasEnd: "#E9D5FF",
  },
];

const EMPTY_DETAILS: Details = {
  brideName: "", brideGothram: "", brideNative: "", brideMother: "", brideFather: "",
  groomName: "", groomGothram: "", groomNative: "", groomMother: "", groomFather: "",
  date: "", time: "", lagnam: "", star: "", venue: "", inviter: "",
};

const DEFAULT_SLOKA_TE = "వక్రతుండ మహాకాయ సూర్యకోటి సమప్రభ । నిర్విఘ్నం కురు మే దేవ సర్వకార్యేషు సర్వదా ॥";
const DEFAULT_SLOKA_EN = "Vakratunda Mahakaya Surya Koti Sama Prabha, Nirvighnam Kuru Me Deva Sarva Karyeshu Sarvada.";

const LABELS: Record<DetailKey, { te: string; en: string }> = {
  brideName: { te: "వధువు పేరు", en: "Bride's name" },
  brideGothram: { te: "గోత్రం", en: "Gotra" },
  brideNative: { te: "స్వస్థలం", en: "Hometown" },
  brideMother: { te: "తల్లి పేరు", en: "Mother's name" },
  brideFather: { te: "తండ్రి పేరు", en: "Father's name" },
  groomName: { te: "వరుడి పేరు", en: "Groom's name" },
  groomGothram: { te: "గోత్రం", en: "Gotra" },
  groomNative: { te: "స్వస్థలం", en: "Hometown" },
  groomMother: { te: "తల్లి పేరు", en: "Mother's name" },
  groomFather: { te: "తండ్రి పేరు", en: "Father's name" },
  date: { te: "ముహూర్తం తేదీ", en: "Wedding date" },
  time: { te: "సమయం", en: "Time" },
  lagnam: { te: "లగ్నం", en: "Lagnam" },
  star: { te: "నక్షత్రం", en: "Nakshatra" },
  venue: { te: "కల్యాణ ప్లాట్‌ఫారమ్ / చిరునామా", en: "Venue / address" },
  inviter: { te: "ఆహ్వానించేవారు", en: "Invited by" },
};

export default function LagnaPatrikaStudio() {
  const { lang } = useLang();
  const te = lang === "te";
  const [theme, setTheme] = useState<LagnaTheme>("gold");
  const [sloka, setSloka] = useState("");
  const [details, setDetails] = useState<Details>(EMPTY_DETAILS);
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState("");
  const exportSequence = useRef(0);
  const currentTheme = THEMES.find((candidate) => candidate.id === theme) ?? THEMES[0];
  const slokaText = sloka.trim() || (te ? DEFAULT_SLOKA_TE : DEFAULT_SLOKA_EN);
  const siteUrl = `${SITE_CONFIG.siteUrl.replace(/\/$/, "")}/lagna-patrika`;
  const displayValue = (value: string) => value.trim() || "—";

  const shareText = [
    te ? "• మన వివాహ • Mana Vivaha — శుభ లగ్న పత్రిక •" : "• Mana Vivaha (మన వివాహ) — Wedding Invitation •",
    te ? "• శ్రీరస్తు • శుభమస్తు • అవిఘ్నమస్తు" : "• Sri Rastu • Shubhamastu • Avighnamastu",
    "",
    `${te ? "• వధువు" : "• Bride"}: ${displayValue(details.brideName)}${details.brideGothram.trim() ? ` (${te ? "గోత్రం" : "Gotra"}: ${details.brideGothram.trim()})` : ""}`,
    `${te ? "తల్లిదండ్రులు" : "Parents"}: ${[details.brideMother, details.brideFather].map((value) => value.trim()).filter(Boolean).join(" & ") || "—"}`,
    `${te ? "స్వస్థలం" : "Hometown"}: ${displayValue(details.brideNative)}`,
    "",
    `${te ? "• వరుడు" : "• Groom"}: ${displayValue(details.groomName)}${details.groomGothram.trim() ? ` (${te ? "గోత్రం" : "Gotra"}: ${details.groomGothram.trim()})` : ""}`,
    `${te ? "తల్లిదండ్రులు" : "Parents"}: ${[details.groomMother, details.groomFather].map((value) => value.trim()).filter(Boolean).join(" & ") || "—"}`,
    `${te ? "స్వస్థలం" : "Hometown"}: ${displayValue(details.groomNative)}`,
    "",
    `${te ? "• వివాహ తేదీ" : "• Wedding date"}: ${displayValue(details.date)}`,
    `${te ? "• శుభ ముహూర్తం" : "• Auspicious time"}: ${displayValue(details.time)}${details.lagnam.trim() ? ` (${details.lagnam.trim()})` : ""}`,
    `${te ? "• నక్షత్రం" : "• Nakshatra"}: ${displayValue(details.star)}`,
    `${te ? "• కల్యాణ ప్లాట్‌ఫారమ్" : "• Venue"}: ${displayValue(details.venue)}`,
    "",
    te ? "• విచ్చేసి నూతన వధూవరులను ఆశీర్వదించగలరు." : "• Please join us and bless the couple.",
    `${te ? "ఆహ్వానించేవారు" : "Invited by"}: ${displayValue(details.inviter)}`,
    "",
    `${te ? "డిజిటల్ లగ్న పత్రిక" : "Create your digital invitation"}: ${siteUrl}`,
  ].join("\n");
  const waShareUrl = `https://wa.me/?text=${encodeURIComponent(shareText)}`;

  const updateDetail = (key: DetailKey, value: string) => {
    setDetails((current) => ({ ...current, [key]: value }));
  };

  const field = (key: DetailKey, span = false) => {
    const label = te ? LABELS[key].te : LABELS[key].en;
    return (
      <label key={key} className={`block min-w-0 ${span ? "sm:col-span-2" : ""}`} htmlFor={`patrika-${key}`}>
        <span className="mb-1 block text-xs font-semibold text-gray-700">{label}</span>
        <input
          id={`patrika-${key}`}
          type="text"
          value={details[key]}
          onChange={(event) => updateDetail(key, event.target.value)}
          placeholder={label}
          autoComplete="off"
          className="w-full min-w-0 rounded-xl border border-gray-200 bg-white px-3 py-2.5 text-base outline-none transition focus:border-maroon focus:ring-2 focus:ring-maroon/15 sm:text-sm"
        />
      </label>
    );
  };

  const handleDownloadHD = () => {
    setDownloading(true);
    setDownloadError("");
    // A card with no names is a blank sheet of em dashes, and it is easy to
    // download one by mistake and send it on. Require the two names that make
    // it an invitation before exporting, the same way the biodata studio
    // refuses to export before a religion is chosen.
    if (!details.brideName.trim() || !details.groomName.trim()) {
      setDownloadError(
        te
          ? "కార్డ్ డౌన్‌లోడ్ చేయడానికి ముందు వధువు, వరుడి పేర్లు ఇవ్వండి."
          : "Add the bride and groom names before downloading the card.",
      );
      setDownloading(false);
      return;
    }
    try {
      const canvas = document.createElement("canvas");
      const ctx = canvas.getContext("2d");
      if (!ctx) throw new Error("Canvas is unavailable");
      canvas.width = 1080;

      type ExportRow = { text: string; size: number; weight?: string; color?: string; gap?: number; width?: number };
      const rows: ExportRow[] = [];
      const add = (text: string, size: number, weight = "", color = "#222222", gap = 12, width = 920) => rows.push({ text, size, weight, color, gap, width });
      const parentNames = (mother: string, father: string) => [mother, father].map((value) => value.trim()).filter(Boolean).join(" & ") || "—";
      const person = (role: string, name: string, gotra: string, mother: string, father: string, home: string) => {
        add(role, 28, "bold", currentTheme.accent);
        add(displayValue(name), 36, "bold");
        add(`${te ? "గోత్రం" : "Gotra"}: ${displayValue(gotra)}`, 25, "", "#555555");
        add(`${te ? "తల్లిదండ్రులు" : "Parents"}: ${parentNames(mother, father)}`, 23, "", "#555555");
        add(`${te ? "స్వస్థలం" : "Hometown"}: ${displayValue(home)}`, 23, "", "#555555", 34);
      };
      add(te ? "॥ శ్రీరస్తు • శుభమస్తు • అవిఘ్నమస్తు ॥" : "Sri Rastu • Shubhamastu • Avighnamastu", 32, "bold", currentTheme.accent);
      add(slokaText, 22, "italic", "#555555", 30);
      add(te ? "• శుభ లగ్న పత్రిక •" : "• Auspicious Wedding Invitation •", 42, "bold", currentTheme.accent, 34);
      person(te ? "• వధువు" : "• Bride", details.brideName, details.brideGothram, details.brideMother, details.brideFather, details.brideNative);
      person(te ? "• వరుడు" : "• Groom", details.groomName, details.groomGothram, details.groomMother, details.groomFather, details.groomNative);
      const panelFirst = rows.length;
      add(te ? "• శుభ ముహూర్త వివరాలు" : "• Wedding Ceremony Details", 30, "bold", currentTheme.accent, 20, 800);
      add(`${te ? "తేదీ" : "Date"}: ${displayValue(details.date)}`, 26, "", "#222222", 12, 800);
      add(`${te ? "సమయం" : "Time"}: ${displayValue(details.time)}`, 26, "", "#222222", 12, 800);
      add(`${te ? "లగ్నం" : "Lagnam"}: ${displayValue(details.lagnam)}`, 26, "", "#222222", 12, 800);
      add(`${te ? "నక్షత్రం" : "Nakshatra"}: ${displayValue(details.star)}`, 26, "", "#222222", 12, 800);
      add(`${te ? "ప్లాట్‌ఫారమ్" : "Venue"}: ${displayValue(details.venue)}`, 24, "", "#222222", 65, 800);
      const panelLast = rows.length - 1;
      add(`${te ? "ఆహ్వానించేవారు" : "Invited by"}: ${displayValue(details.inviter)}`, 23, "bold", "#444444", 60);

      let y = 80;
      const layout = rows.map((row) => {
        const font = `${row.weight || ""} ${row.size}px sans-serif`.trim();
        ctx.font = font;
        const lines = wrapCanvasText(ctx, row.text, row.width || 920);
        const lineHeight = row.size * 1.65;
        const entry = { ...row, font, lines, lineHeight, y, bottom: y + lines.length * lineHeight };
        y = entry.bottom + (row.gap || 0);
        return entry;
      });
      canvas.height = Math.max(1620, Math.ceil(y + 150));
      // Avoid a blank/failed browser canvas for an exceptionally large pasted value.
      if (canvas.height > 16384) throw new Error("Invitation is too long to export safely");
      const gradient = ctx.createLinearGradient(0, 0, 0, canvas.height);
      gradient.addColorStop(0, currentTheme.canvasStart);
      gradient.addColorStop(0.5, currentTheme.canvasMiddle);
      gradient.addColorStop(1, currentTheme.canvasEnd);
      ctx.fillStyle = gradient;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.strokeStyle = currentTheme.accent;
      ctx.lineWidth = 16;
      ctx.strokeRect(30, 30, canvas.width - 60, canvas.height - 60);
      ctx.lineWidth = 4;
      ctx.strokeRect(50, 50, canvas.width - 100, canvas.height - 100);
      const panelTop = layout[panelFirst].y - 20;
      const panelHeight = layout[panelLast].bottom + 25 - panelTop;
      ctx.fillStyle = "rgba(255, 255, 255, 0.72)";
      ctx.fillRect(100, panelTop, canvas.width - 200, panelHeight);
      ctx.lineWidth = 2;
      ctx.strokeRect(100, panelTop, canvas.width - 200, panelHeight);
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      for (const row of layout) {
        ctx.font = row.font;
        ctx.fillStyle = row.color || "#222222";
        row.lines.forEach((line, index) => ctx.fillText(line, canvas.width / 2, row.y + index * row.lineHeight));
      }
      ctx.fillStyle = currentTheme.accent;
      ctx.font = "bold 22px sans-serif";
      ctx.fillText(te ? "మన వివాహ • Mana Vivaha • తెలుగు మ్యాట్రిమోనీ" : "Mana Vivaha (మన వివాహ) • Telugu Matrimony", canvas.width / 2, canvas.height - 110);
      ctx.font = "20px sans-serif";
      ctx.fillStyle = "#555555";
      ctx.fillText(SITE_CONFIG.domain, canvas.width / 2, canvas.height - 70);

      const originalNames = [details.groomName.trim(), details.brideName.trim()];
      const preservedNameParts = originalNames.map((name) => name.replace(/\s+/g, "_"));
      const slugParts = originalNames.map((name) => name
        .normalize("NFKD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/\s+/g, "_")
        .replace(/[^A-Za-z0-9_-]/g, "")
        .replace(/[-_]{2,}/g, "-")
        .replace(/^[-_]+|[-_]+$/g, ""));
      // Keep the readable slug only when neither name loses any characters (spaces may become underscores).
      const slugIsLossy = slugParts.some((part, index) => part !== preservedNameParts[index]);
      const readablePrefix = slugIsLossy ? "" : `${slugParts.join("-")}_`;
      const now = new Date();
      const two = (value: number) => String(value).padStart(2, "0");
      const localDate = `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
      const localTime = `${two(now.getHours())}${two(now.getMinutes())}${two(now.getSeconds())}${String(now.getMilliseconds()).padStart(3, "0")}`;
      // The sequence resets on remount; the local millisecond timestamp makes that safe for ordinary downloads.
      // It only covers same-instant repeats within this mount, so no persistent/global counter is needed.
      const sequence = String(++exportSequence.current).padStart(4, "0");
      const link = document.createElement("a");
      link.download = `Lagna_Patrika_${readablePrefix}${localDate}_${localTime}_${sequence}.jpg`;
      link.href = canvas.toDataURL("image/jpeg", 0.95);
      link.click();
    } catch (error) {
      console.error("Lagna Patrika download failed:", error);
      setDownloadError(te ? "కార్డ్ డౌన్‌లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "The card could not be downloaded. Please try again.");
    } finally {
      setDownloading(false);
    }
  };

  const groupHeading = (icon: string, title: string) => (
    <h3 className="flex items-center gap-2 text-sm font-extrabold text-gray-900">{icon} {title}</h3>
  );

  const previewPerson = (
    role: string,
    name: string,
    gotra: string,
    mother: string,
    father: string,
    home: string,
    tint: "rose" | "amber",
  ) => (
    <section className="min-w-0 rounded-2xl border border-gold/30 bg-white/75 p-4 text-left shadow-sm" aria-label={role}>
      <h4 className={`mb-2 text-xs font-bold uppercase tracking-wider ${tint === "rose" ? "text-rose-800" : "text-amber-800"}`}>{role}</h4>
      <p className="break-words text-lg font-extrabold text-gray-900">{displayValue(name)}</p>
      <dl className="mt-2 space-y-1.5 text-sm text-gray-700">
        <div className="flex flex-wrap gap-x-1"><dt className="font-semibold">{te ? "గోత్రం:" : "Gotra:"}</dt><dd className="min-w-0 break-words">{displayValue(gotra)}</dd></div>
        <div className="flex flex-wrap gap-x-1"><dt className="font-semibold">{te ? "తల్లిదండ్రులు:" : "Parents:"}</dt><dd className="min-w-0 break-words">{[mother, father].map((value) => value.trim()).filter(Boolean).join(" & ") || "—"}</dd></div>
        <div className="flex flex-wrap gap-x-1"><dt className="font-semibold">{te ? "స్వస్థలం:" : "Hometown:"}</dt><dd className="min-w-0 break-words">{displayValue(home)}</dd></div>
      </dl>
    </section>
  );

  return (
    <div className="mv-wedding-workspace min-h-dvh bg-[#FDFBF7] px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-6xl">
        <header className="mb-8 text-center">
          <div className="mb-3 inline-flex max-w-full items-center gap-2 rounded-full border border-gold/40 bg-gold/15 px-4 py-2 text-xs font-bold text-maroon">
            {te ? "ఉచిత తెలుగు డిజిటల్ లగ్న పత్రిక స్టూడియో" : "Free Telugu Wedding Invitation Studio"}
          </div>
          <h1 className="text-3xl font-extrabold text-maroon sm:text-4xl">
            {te ? "శుభ లగ్న పత్రిక జనరేటర్" : "Telugu Lagna Patrika Studio"}
          </h1>
          <p className="mx-auto mt-2 max-w-2xl text-sm leading-relaxed text-gray-700">
            {te
              ? "వధూవరులు, ముహూర్తం, ప్లాట్‌ఫారమ్ వివరాలతో సాంప్రదాయ లగ్న పత్రికను రూపొందించి WhatsAppలో పంచుకోండి లేదా HD కార్డ్‌గా డౌన్‌లోడ్ చేసుకోండి."
              : "Create a traditional Telugu wedding invitation with your ceremony details, then share it on WhatsApp or download a high-resolution card."}
          </p>
        </header>

        <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12 lg:gap-8">
          <section className="min-w-0 space-y-6 rounded-3xl border border-gold/30 bg-white p-5 shadow-xl sm:p-6 lg:col-span-5" aria-labelledby="patrika-editor-title">
            <h2 id="patrika-editor-title" className="flex items-center gap-2 border-b border-gray-100 pb-3 text-lg font-bold text-maroon">
              <PencilLine className="h-4 w-4" aria-hidden="true" />{te ? "ఆహ్వాన వివరాలు" : "Invitation details"}
            </h2>

            <fieldset>
              <legend className="mb-2 text-xs font-bold uppercase text-gray-700">{te ? "థీమ్ ఎంచుకోండి" : "Choose a theme"}</legend>
              <div className="grid grid-cols-[repeat(auto-fit,minmax(min(7rem,100%),1fr))] gap-2">
                {THEMES.map((candidate) => (
                  <button
                    key={candidate.id}
                    type="button"
                    onClick={() => setTheme(candidate.id)}
                    aria-pressed={theme === candidate.id}
                    className={`min-h-11 rounded-xl border px-2 py-2 text-left text-sm font-bold transition min-[360px]:px-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon focus-visible:ring-offset-2 ${theme === candidate.id ? "border-maroon bg-maroon/10 text-maroon shadow-sm" : "border-gray-200 bg-gray-50 text-gray-700 hover:bg-gray-100"}`}
                  >
                    {te ? candidate.nameTe : candidate.nameEn}
                  </button>
                ))}
              </div>
            </fieldset>

            <label className="block">
              <span className="mb-1 block text-xs font-bold text-gray-700">{te ? "ప్రార్థనా శ్లోకం" : "Invocation"}</span>
              <textarea
                rows={4}
                value={sloka}
                onChange={(event) => setSloka(event.target.value)}
                placeholder={te ? DEFAULT_SLOKA_TE : DEFAULT_SLOKA_EN}
                className="w-full resize-y rounded-xl border border-gray-200 bg-white px-3 py-2.5 text-base outline-none transition focus:border-maroon focus:ring-2 focus:ring-maroon/15 sm:text-sm"
              />
            </label>

            <fieldset className="space-y-3 rounded-2xl border border-rose-200/70 bg-rose-50/60 p-4">
              <legend className="px-1 text-sm font-extrabold text-rose-900">{te ? "వధువు వివరాలు" : "Bride details"}</legend>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {field("brideName", true)}{field("brideGothram")}{field("brideNative")}{field("brideMother")}{field("brideFather")}
              </div>
            </fieldset>

            <fieldset className="space-y-3 rounded-2xl border border-amber-200/70 bg-amber-50/60 p-4">
              <legend className="px-1 text-sm font-extrabold text-amber-900">{te ? "వరుడి వివరాలు" : "Groom details"}</legend>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {field("groomName", true)}{field("groomGothram")}{field("groomNative")}{field("groomMother")}{field("groomFather")}
              </div>
            </fieldset>

            <fieldset className="space-y-3 rounded-2xl border border-emerald-200/70 bg-emerald-50/60 p-4">
              <legend className="px-1 text-sm font-extrabold text-emerald-900">{te ? "ముహూర్తం & ప్లాట్‌ఫారమ్" : "Muhurtham & venue"}</legend>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {field("date", true)}{field("time")}{field("lagnam")}{field("star", true)}{field("venue", true)}{field("inviter", true)}
              </div>
            </fieldset>
            <p className="text-xs leading-relaxed text-gray-500">
              {te ? "మీరు ఎంటర్ చేసిన వివరాలు అలాగే యూజ్ అవుతాయి; నమూనా పేర్లు లేదా తేదీలు ముందుగా నింపము." : "Your details are used exactly as entered. No sample names or dates are prefilled."}
            </p>
          </section>

          <section className="min-w-0 space-y-4 lg:col-span-7" aria-labelledby="patrika-preview-title">
            <div className="flex flex-col gap-3 rounded-2xl border border-gold/30 bg-white p-4 shadow-md sm:flex-row sm:items-center sm:justify-between">
              <h2 id="patrika-preview-title" className="text-sm font-bold text-gray-800">{te ? "లైవ్ ప్రివ్యూ & డౌన్‌లోడ్" : "Live preview & actions"}</h2>
              <div className="flex flex-col gap-2 sm:flex-row">
                <LocaleAnchor
                  href={waShareUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={te ? "WhatsApp ఇన్విటేషన్" : "WhatsApp invitation"}
                  className="inline-flex min-h-11 items-center justify-center gap-2 rounded-full bg-[#25D366] px-4 py-2 text-sm font-bold text-white shadow-md transition hover:brightness-110 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-green-700 focus-visible:ring-offset-2 active:scale-[.98]"
                >
                  <WhatsAppIcon className="h-4 w-4" mono />
                  <span>{te ? "WhatsApp ఇన్విటేషన్" : "WhatsApp invitation"}</span>
                </LocaleAnchor>
                <button
                  type="button"
                  onClick={handleDownloadHD}
                  disabled={downloading}
                  className="inline-flex min-h-11 items-center justify-center gap-2 rounded-full bg-maroon px-4 py-2 text-sm font-bold text-white shadow-md transition hover:bg-maroon-dark focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon focus-visible:ring-offset-2 active:scale-[.98] disabled:cursor-wait disabled:opacity-60"
                >
                  {downloading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Download className="h-4 w-4" aria-hidden="true" />}
                  <span>{downloading ? (te ? "తయారవుతోంది…" : "Preparing…") : (te ? "HD కార్డ్ డౌన్‌లోడ్" : "Download HD card")}</span>
                </button>
              </div>
            </div>
            {downloadError && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{downloadError}</p>}

            <article className={`relative min-w-0 overflow-hidden rounded-3xl border-4 ${currentTheme.border} ${currentTheme.background} p-5 text-center shadow-2xl sm:p-8`}>
              <div className={`pointer-events-none absolute inset-2 rounded-2xl border-2 ${currentTheme.border} opacity-40 sm:inset-3`} aria-hidden="true" />
              <div className="relative space-y-5">
                <header className="space-y-2">
                  <p className={`text-sm font-bold sm:text-base ${currentTheme.ink}`}>
                    {te ? "॥ శ్రీరస్తు • శుభమస్తు • అవిఘ్నమస్తు ॥" : "Sri Rastu • Shubhamastu • Avighnamastu"}
                  </p>
                  <p className="mx-auto max-w-2xl break-words text-xs italic leading-relaxed text-gray-700 sm:text-sm">{slokaText}</p>
                </header>
                <h3 className={`inline-flex max-w-full items-center justify-center rounded-full border border-gold/40 bg-white/80 px-4 py-2 text-xl font-extrabold shadow-md sm:px-8 sm:text-2xl ${currentTheme.ink}`}>
                  • {te ? "శుభ లగ్న పత్రిక" : "Wedding Invitation"} •
                </h3>
                <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-2 sm:gap-4">
                  {previewPerson(te ? "• వధువు" : "• Bride", details.brideName, details.brideGothram, details.brideMother, details.brideFather, details.brideNative, "rose")}
                  {previewPerson(te ? "• వరుడు" : "• Groom", details.groomName, details.groomGothram, details.groomMother, details.groomFather, details.groomNative, "amber")}
                </div>
                <section className="rounded-2xl border border-gold/40 bg-white/85 p-4 text-center shadow-md sm:p-5">
                  <h4 className={`text-sm font-bold uppercase tracking-wide ${currentTheme.ink}`}>
                    • {te ? "శుభ ముహూర్త వివరాలు" : "Ceremony details"}
                  </h4>
                  <p className="mt-2 break-words text-base font-extrabold text-maroon sm:text-lg">{displayValue(details.date)}</p>
                  <p className="break-words text-sm font-semibold text-gray-800">
                    {displayValue(details.time)}{details.lagnam.trim() ? ` · ${te ? "లగ్నం" : "Lagnam"}: ${details.lagnam}` : ""}
                  </p>
                  <p className="mt-1 break-words text-sm text-gray-700"><span className="font-semibold">{te ? "నక్షత్రం:" : "Nakshatra:"}</span> {displayValue(details.star)}</p>
                  <p className="mt-3 break-words border-t border-gray-200 pt-3 text-sm text-gray-700">
                    • <span className="font-semibold">{te ? "కల్యాణ ప్లాట్‌ఫారమ్:" : "Venue:"}</span> {displayValue(details.venue)}
                  </p>
                </section>
                <p className="break-words text-sm text-gray-700">
                  <span className="font-semibold">{te ? "ఆహ్వానించేవారు:" : "Invited by:"}</span> {displayValue(details.inviter)}
                </p>
                <footer className="break-words text-xs font-bold tracking-wide text-gray-700">
                  {te ? "మన వివాహ • Mana Vivaha • తెలుగు మ్యాట్రిమోనీ" : "Mana Vivaha (మన వివాహ) • Telugu Matrimony"} | {SITE_CONFIG.domain}
                </footer>
              </div>
            </article>
          </section>
        </div>
      </div>
    </div>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
