"use client";

import "@/components/wedding-tools-workspace.css";


import { apiDisplayMessage, readApiJson } from "@/lib/api";
import { biodataProfileFields } from "./biodata-map.mjs";
import { religionFieldsVisible } from "../me/me-religion-fields.mjs";
/**
 * 🎴 MANA VIVAHA — FREE TELUGU MARRIAGE BIODATA HD JPG STUDIO
 * ====================================================================
 * • 4 Regal Auspicious Themes (Royal Velvet Maroon 🪔, Temple Gold 🦚, Divine Rose 🌸, Imperial Navy 💎)
 * • Authentic Community Context (Hindu with Vedic Horoscope, Muslim with Nikah/Sect/Namaz, Christian with Church/Denomination)
 * • Zero Misplaced Slokas — Direct, respectful, ultra-clean details for each tradition
 * • Auto-fill from a registered Profile ID
 * • Optional QR Code linking to a profile when a registered Profile ID is entered
 * • 1-Click High-Definition JPG Download (Pixel-Perfect 2.5x Resolution for WhatsApp & Print)
 * • WhatsApp sharing with a clear note that biodata details are not independently verified
 */

import { useState, useEffect, useRef, useCallback } from "react";
import Link from "@/components/LocaleLink";
import Image from "next/image";
import { toJpeg } from "html-to-image";
import QRCode from "qrcode";
import { useLang } from "@/lib/lang";
import { stateFullName } from "@/lib/telugu-data";
import { SITE_CONFIG } from "@/lib/site-config";
import { WhatsAppIcon } from "@/components/BrandIcons";
import { Image as ImageIcon, CalendarDays, GraduationCap, BriefcaseBusiness, Building2, MapPin, Wallet, UsersRound, Phone, Link as LinkIcon, IdCard, Eye, PencilLine, Download, Zap, Palette, Upload, FileText } from "lucide-react";

type Religion = "Hindu" | "Muslim" | "Christian" | "Other";
type ReligionChoice = Religion | "";
type LanguageCopy = { te: string[]; en: string[] };

const religionFromProfile = (value: unknown): ReligionChoice => {
  if (typeof value !== "string") return "";
  return (["Hindu", "Muslim", "Christian", "Other"] as const).find(
    choice => choice.toLowerCase() === value.trim().toLowerCase(),
  ) || "";
};

const createEmptyBiodata = () => ({
  fullName: "",
  gender: "Bride",
  maritalStatus: "",
  isSecondMarriage: false,
  dob: "",
  tob: "",
  height: "",
  complexion: "",
  motherTongue: "",
  caste: "",
  subCaste: "",
  // Hindu Astrological fields
  gothram: "",
  star: "",
  rasi: "",
  lagnam: "",
  dosham: "",
  // Muslim specific fields
  islamicSect: "",
  islamicJamath: "",
  namazStatus: "",
  // Christian specific fields
  christianDenomination: "",
  churchName: "",
  baptismStatus: "",
  // Career & Education
  education: "",
  educationDetail: "",
  job: "",
  company: "",
  salary: "",
  workLocation: "",
  // Family Lineage & Assets
  fatherName: "",
  fatherOccupation: "",
  motherName: "",
  motherOccupation: "",
  siblings: "",
  nativePlace: "",
  houseName: "",
  diet: "",
  properties: "",
  familyValues: "",
  // Contact
  contactPerson: "",
  phone: "",
  email: "",
  address: "",
  photoUrl: "",
});

/**
 * The one marker this document uses for a field that exists and is empty.
 *
 * Decided 2026-12-25 from an export of both traditions on main 37571b60, not from
 * reading the code. That export marks an empty field three ways, not four: an em
 * dash through the community and horoscope grid and the profile-ID badge, a hyphen
 * on siblings, native place, property and address, and nothing at all beside
 * Community / sub-community.
 *
 * There is NO lone period in this document. An earlier reading of the 21:26 export
 * put one on native place and address; the export refuted it, the value there is a
 * hyphen, and a hyphen and a period are hard to tell apart at the size a 2.5x JPG
 * is read on a phone. That is why the period is not listed above and why it should
 * not be re-opened: the document never had one.
 *
 * An em dash wins because it is what the document's largest block already used, and
 * because it is what an Indian printed form uses for "no value". A hyphen reads as a
 * minus or as a bullet continuation, and on a line like Property / land it can be
 * taken for a value. A blank cell reads as a field the export forgot - and the blank
 * one was the first cell of the six-cell horoscope grid, the position the eye lands
 * on first. The same field printed a bare hyphen alone under its heading on the
 * Other-tradition branch, which nobody had exported before that day, so the worst
 * two instances of this defect were the ones nobody had looked at.
 *
 * What a reader sees is a rhythm failure as much as a character one: five em dashes
 * in a tidy grid, then hyphens in the same cadence in the very next section, so the
 * marker changes character partway down the page.
 *
 * WHICH FIELDS ARE MARKED. A FIXED slot is one the document promises: a label the
 * template prints whether or not there is a value (the horoscope grid, the family
 * rows, the contact rows, the profile-ID badge), or the member's name, which has no
 * label but is the document's subject and cannot be left blank without the page
 * reading as a broken export. An empty fixed slot prints the marker, because a blank
 * beside a printed label is indistinguishable from a dropped value.
 *
 * WHICH ARE NOT. An OPTIONAL slot exists only because there is content: the quick
 * chips under the name, the company / work-location line, the salary, the photo. It
 * is omitted when empty. Marking those would invent fields the document does not
 * promise, and a page of em dashes is noise rather than a deliberate document.
 *
 * THE NAME IS THE ONE CASE THAT NEEDS BOTH RULES. It is a fixed slot, so it prints
 * the marker and is not special-cased to render nothing - a hole where the subject
 * goes, with nothing to explain it, is worse than a mark. What keeps an empty one out
 * of a finished document is the export gate below, not the render: the JPG and the
 * WhatsApp summary both require a name, the preview does not. So the marker stays the
 * rule and the gate is what makes its one awkward instance unreachable.
 */
const EMPTY_FIELD = "—";

/** A fixed slot's value, or the marker when it is empty. */
const fixedField = (value: unknown): string => String(value ?? "").trim() || EMPTY_FIELD;

/** "A (B)", "A", "(B)" - no dangling brackets, no doubled space. */
const pairText = (first: unknown, second: unknown): string => {
  const a = String(first ?? "").trim();
  const b = String(second ?? "").trim();
  if (a && b) return `${a} (${b})`;
  if (a) return a;
  return b ? `(${b})` : "";
};

/** A fixed slot holding two values, or the marker when both are empty. */
const fixedPair = (first: unknown, second: unknown): string => pairText(first, second) || EMPTY_FIELD;

/**
 * The download's file name, built from the name rather than from the gate.
 *
 * A name that is empty, or only spaces, produced "_ManaVivaha_Biodata.jpg" - a leading
 * underscore that travels with the file into whatever the family forwards. Trim,
 * collapse whitespace, drop the characters a file name cannot carry, and fall back to
 * the plain product name when nothing is left. The gate refuses an empty name before
 * this runs, and this stays correct anyway: a gate and a file-name builder are two
 * places, and one of them will drift.
 */
const exportFileName = (fullName: string): string => {
  const base = String(fullName ?? "").trim().replace(/\s+/g, "_").replace(/[\\/:*?"<>|]+/g, "");
  return base ? `${base}_ManaVivaha_Biodata.jpg` : "ManaVivaha_Biodata.jpg";
};

const RELIGION_HEADERS: Record<Religion, LanguageCopy> = {
  Hindu: {
    te: ["|| శ్రీరస్తు — శుభమస్తు — అవిఘ్నమస్తు ||", "|| ఓం శ్రీ లక్ష్మీ వేంకటేశ్వరాయ నమః ||", "|| శ్రీ సీతారామాభ్యాం నమః ||", "|| శ్రీ విఘ్నేశ్వరాయ నమః ||"],
    en: ["|| Shrirastu · Shubhamastu · Avighnamastu ||", "|| Om Sri Lakshmi Venkateswara Namah ||", "|| Sri Sita Ramabhyam Namah ||", "|| Sri Vighneshwaraya Namah ||"],
  },
  Muslim: {
    te: ["بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ (Bismillahir Rahmanir Raheem)", "In the Name of Allah, Most Gracious, Most Merciful", "Nikah Mubarak — Blessed Muslim Matrimony"],
    en: ["In the name of Allah, the Most Gracious, the Most Merciful", "Nikah Mubarak · A blessed union", "With gratitude and prayer"],
  },
  Christian: {
    te: ["యేసుక్రీస్తు నామమున", ' "And the two shall become one flesh" — Mark 10:8 ', " Grace, Peace & Love in Christ Jesus"],
    en: ["In the name of Jesus Christ", ' "And the two shall become one flesh" — Mark 10:8 ', " Grace, peace, and love in Christ Jesus"],
  },
  Other: {
    te: ["శుభ వివాహ బంధం", "మంగళకరమైన జీవిత భాగస్వామ్యం"],
    en: ["A blessed marriage union", "A lifelong partnership"],
  },
};

const THEMES = [
  {
    id: "maroon",
    nameTe: "రాయల్ వెల్వెట్ మెరూన్",
    nameEn: "Royal Velvet Maroon",
    border: "border-[#7A0C2E]",
    canvasBg: "bg-[#FFFDF7]",
    headerBg: "bg-gradient-to-r from-[#59041E] via-[#7A0C2E] to-[#59041E] text-white",
    accent: "text-[#7A0C2E]",
    subAccent: "text-[#B8860B]",
    divider: "border-[#7A0C2E]/20",
    pill: "bg-[#7A0C2E]/10 text-[#7A0C2E] border-[#7A0C2E]/30",
    badgeBg: "bg-[#7A0C2E] text-white",
    frameBorder: "border-[#7A0C2E]",
    goldRing: "ring-[#D4AF37]",
  },
  {
    id: "gold",
    nameTe: "తిరుమల టెంపుల్ గోల్డ్",
    nameEn: "Tirumala Temple Gold",
    border: "border-[#B8860B]",
    canvasBg: "bg-[#FFFDF2]",
    headerBg: "bg-gradient-to-r from-[#8B6508] via-[#B8860B] to-[#8B6508] text-white",
    accent: "text-[#8B6508]",
    subAccent: "text-[#7A0C2E]",
    divider: "border-[#B8860B]/25",
    pill: "bg-[#B8860B]/15 text-[#8B6508] border-[#B8860B]/35",
    badgeBg: "bg-[#B8860B] text-white",
    frameBorder: "border-[#B8860B]",
    goldRing: "ring-[#B8860B]",
  },
  {
    id: "rose",
    nameTe: "కళ్యాణ గులాబీ సిల్క్",
    nameEn: "Divine Silk Rose Gold",
    border: "border-[#A83258]",
    canvasBg: "bg-[#FFF5F8]",
    headerBg: "bg-gradient-to-r from-[#7A1D3B] via-[#A83258] to-[#7A1D3B] text-white",
    accent: "text-[#A83258]",
    subAccent: "text-[#7A0C2E]",
    divider: "border-[#A83258]/20",
    pill: "bg-[#A83258]/10 text-[#A83258] border-[#A83258]/30",
    badgeBg: "bg-[#A83258] text-white",
    frameBorder: "border-[#A83258]",
    goldRing: "ring-[#D4AF37]",
  },
  {
    id: "navy",
    nameTe: "ఇంపీరియల్ రాయల్ నేవీ",
    nameEn: "Imperial Executive Navy",
    border: "border-[#0F1F3C]",
    canvasBg: "bg-[#F4F7FC]",
    headerBg: "bg-gradient-to-r from-[#0A1528] via-[#0F1F3C] to-[#0A1528] text-white",
    accent: "text-[#0F1F3C]",
    subAccent: "text-[#B8860B]",
    divider: "border-[#0F1F3C]/20",
    pill: "bg-[#0F1F3C]/10 text-[#0F1F3C] border-[#0F1F3C]/30",
    badgeBg: "bg-[#0F1F3C] text-white",
    frameBorder: "border-[#0F1F3C]",
    goldRing: "ring-[#D4AF37]",
  },
];

export default function BiodataPage() {
  const { lang } = useLang();
  const te = lang === "te";

  const [religion, setReligion] = useState<ReligionChoice>("");
  const [selectedTheme, setSelectedTheme] = useState(THEMES[0]);
  const headerText = religion ? (te ? RELIGION_HEADERS[religion].te : RELIGION_HEADERS[religion].en)[0] : "";
  const [profileId, setProfileId] = useState("");
  const [documentProfileId, setDocumentProfileId] = useState("");
  const lookupVersion = useRef(0);
  const [lookupMessage, setLookupMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  // A download that succeeds silently looks identical to a button that did nothing.
  const [downloadDone, setDownloadDone] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [nameError, setNameError] = useState("");
  const [qrData, setQrData] = useState<{ profileId: string; dataUrl: string } | null>(null);
  const qrDataUrl = qrData?.profileId === documentProfileId ? qrData.dataUrl : "";

  const canvasRef = useRef<HTMLDivElement>(null);
  const previewHostRef = useRef<HTMLDivElement>(null);
  const [previewFit, setPreviewFit] = useState({ scale: 1, height: 0 });
  const photoInputRef = useRef<HTMLInputElement>(null);
  const nameInputRef = useRef<HTMLInputElement>(null);
  const queryAutofillHandled = useRef(false);

  // Form Data
  const [data, setData] = useState(createEmptyBiodata);

  // The document is authored at a fixed 800px width (the export target). On a
  // phone that width does not fit, so the preview is scaled to the space it has
  // instead of forcing the reader to scroll sideways. The canvas element keeps
  // its 800px layout size, so the JPG export and print output are unchanged.
  useEffect(() => {
    const host = previewHostRef.current;
    const canvas = canvasRef.current;
    if (!host || !canvas) return;
    const measure = () => {
      const available = host.clientWidth;
      const scale = available > 0 ? Math.min(1, available / 800) : 1;
      const height = canvas.offsetHeight;
      setPreviewFit((prev) => (Math.abs(prev.scale - scale) < 0.005 && Math.abs(prev.height - height * scale) < 1
        ? prev
        : { scale, height: Math.round(height * scale) }));
    };
    measure();
    /* A page that cannot construct a ResizeObserver must still render its
       document: older browsers lack it, and the first-paint spec removes it on
       purpose. Measure once here and let the resize listener keep it current. */
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(measure) : null;
    observer?.observe(host);
    observer?.observe(canvas);
    window.addEventListener("resize", measure);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, []);

  const biodataField = (value: unknown, fallback = "") => {
    const text = String(value ?? "").trim();
    if (!text) return "";
    return te ? text : apiDisplayMessage({ message_en: text }, false, fallback);
  };
  const displayBiodataField = (value: unknown) => biodataField(value, te ? "" : "Not available in English");
  const joinedBiodataFields = (...values: string[]) => values.map(value => value.trim()).filter(Boolean).join(" · ");
  const biodataMaritalStatus = (() => {
    const normalized = data.maritalStatus.trim().toLowerCase();
    if (te) return data.maritalStatus;
    if (["pelli kaledu", "never married", "single"].includes(normalized)) return "Never married";
    if (["widow", "widower", "widowed"].includes(normalized)) return "Widowed";
    if (["divorced", "awaiting divorce", "separated"].includes(normalized)) return normalized.replace(/^\\w/, (letter) => letter.toUpperCase());
    return biodataField(data.maritalStatus, "");
  })();

  const biodataTitle = data.isSecondMarriage
    ? (te ? "రీమ్యారేజ్ బయోడేటా" : "Second Marriage Biodata")
    : religion === "Muslim"
    ? (te ? "నికాహ్ బయోడేటా" : "Nikah Biodata")
    : religion === "Christian"
    ? (te ? "క్రైస్తవ వివాహ బయోడేటా" : "Christian Marriage Biodata")
    : (te ? "వివాహ బయోడేటా" : "Marriage Biodata");

  // Generate a profile QR only when a profile ID has been supplied.
  useEffect(() => {
    const cleanId = documentProfileId;
    if (!cleanId) return;
    let cancelled = false;
    const targetUrl = `${SITE_CONFIG.siteUrl.replace(/\/+$/, "")}/search/${encodeURIComponent(cleanId)}`;
    QRCode.toDataURL(targetUrl, {
      width: 140,
      margin: 1,
      color: {
        dark: "#7A0C2E",
        light: "#FFFFFF",
      },
    })
      .then((url) => { if (!cancelled) setQrData({ profileId: cleanId, dataUrl: url }); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [documentProfileId]);

  // Handle Religion Change
  const handleReligionChange = (r: ReligionChoice) => {
    setReligion(r);
    // Keep entered values when changing the view. Only the selected branch is exported.
    // Loading a different profile resets the entire document separately.
  };

  // Pre-fill from a member's Profile ID. Returned member values are kept as supplied.
  const fetchProfile = useCallback(async (id: string) => {
    const cleanId = id.trim().toUpperCase();
    if (!cleanId) {
      setLookupMessage({ ok: false, text: te ? "ప్రొఫైల్ ID ఎంటర్ చేయండి." : "Enter a profile ID." });
      return;
    }
    const version = ++lookupVersion.current;
    setLoading(true);
    setLookupMessage(null);
    try {
      const res = await fetch(`/api/search/${encodeURIComponent(cleanId)}`);
      const json = await readApiJson(res);
      if (version !== lookupVersion.current) return;
      if (!res.ok) {
        setLookupMessage({
          ok: false,
          text: apiDisplayMessage(json, te, te ? "ప్రొఫైల్‌ను లోడ్ చేయలేకపోయాం." : "Could not load that profile."),
        });
        return;
      }
      const p = json.profile || json;
      if (!p?.full_name) {
        setLookupMessage({ ok: false, text: te ? "ఈ IDతో ప్రొఫైల్ దొరకలేదు." : "No profile was found for this ID." });
        return;
      }

      const mStatus = p.marital_status || "";
      const normalizedStatus = String(mStatus).toLowerCase();
      const isRemarriage = ["divorced", "widow", "remarriage", "second"].some((term) => normalizedStatus.includes(term));
      const pRel = religionFromProfile(p.religion);
      setReligion(pRel);
      setDocumentProfileId(cleanId);

      // Each successful import starts a new document, never a blend of people.
      // The field list lives in biodata-map.mjs so it can be tested without a browser:
      // this block used to name nineteen fields and silently drop the rest, which is
      // why father, mother, siblings and the member's own native place printed empty.
      setData({
        ...createEmptyBiodata(),
        ...biodataProfileFields(p, p.state ? stateFullName(p.state, te) : ""),
        maritalStatus: mStatus,
        isSecondMarriage: isRemarriage,
      });
      setLookupMessage({ ok: true, text: pRel
        ? (te ? "ప్రొఫైల్ వివరాలు నింపబడ్డాయి. మతం ఎంపికను ఒకసారి చూసుకోండి." : "Profile details loaded. Review the religion choice.")
        : (te ? "ప్రొఫైల్ వివరాలు నింపబడ్డాయి. మతం తెలియదు; పైన ఎంచుకోండి." : "Profile details loaded. Religion was not supplied; choose it above.") });
    } catch {
      if (version === lookupVersion.current) setLookupMessage({ ok: false, text: te ? "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి." : "A network error occurred. Please try again." });
    } finally {
      if (version === lookupVersion.current) setLoading(false);
    }
  }, [te]);

  // Auto-fill from URL query parameter ?id=... on mount. This stays client-only to
  // avoid server/client hydration differences from reading window.location in render.
  useEffect(() => {
    if (queryAutofillHandled.current) return;
    queryAutofillHandled.current = true;
    const params = new URLSearchParams(window.location.search);
    const urlId = params.get("id")?.trim().toUpperCase();
    if (urlId) {
      setProfileId(urlId);
      void fetchProfile(urlId);
    }
  }, [fetchProfile]);

  // Custom Photo Upload
  const handlePhotoUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const url = URL.createObjectURL(file);
      setData((prev) => ({ ...prev, photoUrl: url }));
    }
  };

  // 1-Click High Definition JPG Generator
  useEffect(() => {
    if (!downloadDone) return;
    const timer = setTimeout(() => setDownloadDone(false), 6000);
    return () => clearTimeout(timer);
  }, [downloadDone]);

  /**
   * A name is required by the two artefacts that leave the browser - the JPG and the
   * WhatsApp summary - and by nothing else. The preview stays open without one, so a
   * family can see the layout before typing; only what goes to another family is
   * gated. That split is why this is not just a bossy form.
   *
   * It is also why the JPG and the share text can no longer describe an empty name two
   * different ways - the JPG printing the document's marker where the name goes, the
   * share text dropping the line. Both are unreachable with no name, so they agree by
   * construction rather than by two conditionals being kept in step.
   *
   * The attribute `required` is on the input as well, and it is not the guard: there is
   * no form submit to run it, and a client can bypass anything. This is the guard.
   */
  const requireName = () => {
    if (data.fullName.trim()) return true;
    setNameError(te
      ? "JPG డౌన్‌లోడ్ లేదా WhatsApp షేర్ చేయడానికి పూర్తి పేరు ఇవ్వండి."
      : "Add the full name to download the JPG or share it on WhatsApp.");
    setIsEditing(true);
    window.setTimeout(() => {
      nameInputRef.current?.scrollIntoView({ block: "center" });
      nameInputRef.current?.focus();
    }, 0);
    return false;
  };

  const downloadHDJpg = async () => {
    if (!canvasRef.current || !religion || loading) return;
    if (!requireName()) return;
    setDownloading(true);
    try {
      const dataUrl = await toJpeg(canvasRef.current, {
        quality: 0.96,
        pixelRatio: 2.5, // Ultra-sharp 2.5x HD resolution for print & WhatsApp
        backgroundColor: "#FFFFFF",
        // Computed mx-auto margins belong to the page layout, not the exported
        // document. html-to-image otherwise preserves the desktop left offset
        // inside its fixed-width SVG and clips the right edge of the JPG.
        style: { margin: "0", transform: "none" },
      });
      const link = document.createElement("a");
      link.download = exportFileName(data.fullName);
      link.href = dataUrl;
      link.click();
      setDownloadDone(true);
    } catch (err) {
      console.error("Error generating JPG biodata:", err);
      alert(te ? "బయోడేటా JPG డౌన్‌లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "The biodata JPG could not be downloaded. Please try again.");
    }
    setDownloading(false);
  };

  // Share a language-matched biodata summary. Member-entered names remain proper names;
  // other English-mode fields are hidden when an English value is unavailable.
  const shareOnWhatsApp = () => {
    if (!religion || loading) return;
    if (!requireName()) return;
    const brand = te ? "మన వివాహ (Mana Vivaha)" : "Mana Vivaha (మన వివాహ)";
    const field = (value: unknown) => biodataField(value, te ? "" : "Not available in English");
    const headerPrefix = `👑 *${brand} — ${biodataTitle}*\n${headerText}`;
    const lines = [
      headerPrefix,
      "━━━━━━━━━━━━━━━━━━━━━━━━━━",
      data.fullName ? `👤 *${te ? "పేరు" : "Name"}:* ${data.fullName}${field(data.height) ? ` (${field(data.height)})` : ""}` : "",
      data.dob || field(data.height) ? `🎂 *${te ? "పుట్టిన తేదీ / ఎత్తు" : "Date of birth / height"}:* ${[data.dob, field(data.height)].filter(Boolean).join(" · ")}` : "",
      biodataMaritalStatus ? `💍 *${te ? "వైవాహిక స్టేటస్" : "Marital status"}:* ${biodataMaritalStatus}` : "",
      religion === "Muslim" ? [
        field(data.islamicSect) || field(data.islamicJamath) ? `🕌 *${te ? "ఫిర్కా / జమాత్" : "Sect / Jamath"}:* ${[field(data.islamicSect), field(data.islamicJamath)].filter(Boolean).join(" · ")}` : "",
        field(data.namazStatus) ? `🕌 *${te ? "నమాజ్ / దీన్ స్టేటస్" : "Prayer / faith practice"}:* ${field(data.namazStatus)}` : "",
      ].filter(Boolean).join("\n") : "",
      religion === "Christian" ? [
        field(data.christianDenomination) ? `⛪ *${te ? "తెగ / డినామినేషన్" : "Denomination"}:* ${field(data.christianDenomination)}` : "",
        field(data.churchName) ? `⛪ *${te ? "చర్చి / పారిష్" : "Church / parish"}:* ${field(data.churchName)}` : "",
        field(data.baptismStatus) ? `⛪ *${te ? "బాప్టిజం స్టేటస్" : "Baptism status"}:* ${field(data.baptismStatus)}` : "",
      ].filter(Boolean).join("\n") : "",
      religion === "Other" && [field(data.caste), field(data.subCaste)].some(Boolean)
        ? `*${te ? "సమాజం" : "Community"}:* ${[field(data.caste), field(data.subCaste)].filter(Boolean).join(" · ")}` : "",
      religion === "Hindu" ? [
        [field(data.caste), field(data.subCaste), field(data.gothram)].some(Boolean)
          ? `💍 *${te ? "కులం / ఉపకులం / గోత్రం" : "Community / sub-community / gothram"}:* ${[field(data.caste), field(data.subCaste), field(data.gothram)].filter(Boolean).join(" · ")}` : "",
        [field(data.star), field(data.rasi), field(data.lagnam)].some(Boolean)
          ? `⭐ *${te ? "నక్షత్రం / రాశి / లగ్నం" : "Nakshatra / moon sign / ascendant"}:* ${[field(data.star), field(data.rasi), field(data.lagnam)].filter(Boolean).join(" · ")}` : "",
        field(data.dosham) ? `🪔 *${te ? "కుజ దోషం" : "Manglik status"}:* ${field(data.dosham)}` : "",
      ].filter(Boolean).join("\n") : "",
      field(data.education) || field(data.educationDetail) ? `🎓 *${te ? "విద్య" : "Education"}:* ${[field(data.education), field(data.educationDetail)].filter(Boolean).join(" · ")}` : "",
      field(data.job) || field(data.company) ? `💼 *${te ? "ఉద్యోగం / సంస్థ" : "Work / company"}:* ${[field(data.job), field(data.company)].filter(Boolean).join(" · ")}` : "",
      field(data.salary) ? `💰 *${te ? "వార్షిక ఆదాయం" : "Annual income"}:* ${field(data.salary)}` : "",
      field(data.workLocation) ? `📍 *${te ? "పని ప్లేస్" : "Work location"}:* ${field(data.workLocation)}` : "",
      data.fatherName || field(data.fatherOccupation) || data.motherName || field(data.motherOccupation) || field(data.siblings) || field(data.nativePlace) || field(data.properties)
        ? `👨‍👩‍👧 *${te ? "కుటుంబ వివరాలు" : "Family details"}:*\n${[
            data.fatherName || field(data.fatherOccupation) ? `• ${te ? "తండ్రి" : "Father"}: ${[data.fatherName, field(data.fatherOccupation)].filter(Boolean).join(" · ")}` : "",
            data.motherName || field(data.motherOccupation) ? `• ${te ? "తల్లి" : "Mother"}: ${[data.motherName, field(data.motherOccupation)].filter(Boolean).join(" · ")}` : "",
            field(data.siblings) ? `• ${te ? "తోబుట్టువులు" : "Siblings"}: ${field(data.siblings)}` : "",
            field(data.nativePlace) ? `• ${te ? "సొంత ఊరు" : "Native place"}: ${field(data.nativePlace)}` : "",
            field(data.properties) ? `• ${te ? "ఆస్తులు" : "Assets"}: ${field(data.properties)}` : "",
          ].filter(Boolean).join("\n")}`
        : "",
      data.contactPerson || data.phone ? `📞 *${te ? "సంప్రదింపు" : "Contact"}:* ${[data.contactPerson, data.phone].filter(Boolean).join(" · ")}` : "",
      field(data.address) ? `📍 *${te ? "చిరునామా" : "Address"}:* ${field(data.address)}` : "",
      "━━━━━━━━━━━━━━━━━━━━━━━━━━",
      `ℹ️ *${te ? "ఈ బయోడేటాలోని వివరాలను సభ్యుడు ఇచ్చారు; అవి వెరిఫై చేయలేదు." : "Biodata details were supplied by the member and have not been independently verified."}*`,
      documentProfileId ? `👉 ${SITE_CONFIG.siteUrl.replace(/\/+$/, "")}/search/${encodeURIComponent(documentProfileId)}` : "",
    ].filter(Boolean);

    window.open(`https://wa.me/?text=${encodeURIComponent(lines.join("\n"))}`, "_blank", "noopener,noreferrer");
  };

  return (
    <div className="mv-wedding-workspace min-h-dvh bg-[#FAF7F2] py-6 sm:py-10 px-3 sm:px-6 font-sans">
      <div className="max-w-6xl mx-auto space-y-6">
        
        {/* ================= TOP STUDIO CONTROLS (NO PRINT) ================= */}
        <div className="bg-white rounded-3xl p-5 sm:p-7 shadow-md border border-gold/40 space-y-5">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-slate-100 pb-5">
            <div>
              <div className="inline-flex items-center gap-2 bg-amber-50 border border-gold/40 rounded-full px-3 py-1 text-xs font-bold text-maroon mb-1.5">
                <IdCard aria-hidden="true" className="h-4 w-4 shrink-0" /> <span>{te ? "మన వివాహ రాయల్ బయోడేటా స్టూడియో" : "Mana Vivaha Marriage Biodata Studio"}</span>
              </div>
              <h1 className="text-xl sm:text-2xl font-black text-navy">
                {te ? "తెలుగు వివాహ బయోడేటా రూపొందించండి" : "Create a Marriage Biodata"}
              </h1>
              <p className="text-xs text-slate-500 mt-1">
                {te ? "మీరు ఇచ్చిన వివరాలతో సంప్రదాయ శైలిలో బయోడేటాను రూపొందించి, JPGగా డౌన్‌లోడ్ చేయండి." : "Create a shareable biodata in a traditional style and download it as a JPG."}
              </p>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                {te ? "ప్రొఫైల్ నుంచి వచ్చిన వివరాలు సభ్యులు ఇచ్చినవే; అవి వెరిఫై చేయలేదు." : "Profile details are member-submitted and are not independently verified."}
              </p>
            </div>

            {/* Action Buttons */}
            <div className="flex flex-wrap items-center gap-2.5 shrink-0">
              <button
                type="button"
                onClick={() => setIsEditing(!isEditing)}
                className={`inline-flex items-center gap-2 px-4 py-2.5 rounded-2xl text-xs sm:text-sm font-bold transition border ${
                  isEditing ? "bg-amber-100 border-amber-300 text-amber-900 shadow-xs" : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50"
                }`}
              >
                {isEditing ? <Eye aria-hidden="true" className="h-4 w-4 shrink-0" /> : <PencilLine aria-hidden="true" className="h-4 w-4 shrink-0" />}
                {isEditing ? (te ? "ప్రివ్యూ చూపించండి" : "Preview") : (te ? "వివరాలను ఎడిట్ చేయండి" : "Edit details")}
              </button>

              <button
                type="button"
                onClick={downloadHDJpg}
                disabled={downloading || loading || !religion}
                aria-describedby={!religion ? "biodata-religion-help" : undefined}
                className="px-5 py-2.5 rounded-2xl gold-gradient text-maroon font-black text-xs sm:text-sm shadow-md hover:brightness-105 transition flex items-center gap-2 disabled:opacity-50"
              >
                {downloading ? (
                  <>
                    <div className="w-4 h-4 border-2 border-maroon border-t-transparent rounded-full animate-spin" />
                    <span>{te ? "JPG సిద్ధమవుతోంది…" : "Preparing JPG…"}</span>
                  </>
                ) : (
                  <>
                    <Download aria-hidden="true" className="h-4 w-4 shrink-0" />
                    <span>{te ? "HD JPG డౌన్‌లోడ్ చేయండి" : "Download HD JPG"}</span>
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={shareOnWhatsApp}
                disabled={loading || !religion}
                aria-describedby={!religion ? "biodata-religion-help" : undefined}
                className="px-5 py-2.5 rounded-2xl bg-[#25D366] text-white font-black text-xs sm:text-sm hover:brightness-105 transition shadow-md flex items-center gap-2 disabled:opacity-50"
              >
                <WhatsAppIcon className="w-4 h-4 fill-white" />
                <span>{te ? "WhatsAppలో పంచుకోండి" : "Share on WhatsApp"}</span>
              </button>
            </div>
          </div>

          <p id="biodata-religion-help" className="text-xs leading-5 text-slate-600">
            {te ? "ముందుగా మతం ఎంచుకోండి; సాధారణ బయోడేటా కోసం Other ఎంచుకోండి. ప్రొఫైల్ నుంచి మతాన్ని ఊహించము. ప్రొఫైల్ లోడ్ చేస్తే ప్రస్తుత వివరాల స్థానంలో ఆ ప్రొఫైల్ వివరాలు వస్తాయి." : "Choose religion first, or Other for a general biodata. We do not guess religion. Loading a profile replaces the current details; its link is added only after a successful load."}
          </p>
          <p className="mt-1 text-xs font-semibold text-[#7A0C2E]" role="status" aria-live="polite"
            aria-label={te ? "డౌన్‌లోడ్ స్టేటస్" : "Download status"}>
            {!religion
              ? (te ? "డౌన్‌లోడ్ కోసం ముందు మతం ఎంచుకోండి." : "Choose a religion before downloading.")
              : downloadDone
                ? (te ? "JPG డౌన్‌లోడ్ అయింది." : "JPG downloaded.")
                : ""}
          </p>

          {/* Quick Toolbar */}
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="biodata-religion">
                {te ? "సంప్రదాయం / మతం" : "Tradition / religion"}
              </label>
              <select
                id="biodata-religion"
                value={religion}
                onChange={(e) => handleReligionChange(religionFromProfile(e.target.value))}
                disabled={loading || downloading}
                aria-describedby="biodata-religion-help"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-800 focus:border-maroon outline-none bg-white"
              >
                <option value="">{te ? "ముందుగా మతం ఎంచుకోండి" : "Choose religion first"}</option>
                <option value="Hindu">{te ? "హిందూ — జాతకం, గోత్రం" : "Hindu — horoscope and gothram"}</option>
                <option value="Muslim">{te ? "ముస్లిం — నికాహ్, శాఖ, నమాజ్" : "Muslim — nikah, sect, and prayer practice"}</option>
                <option value="Christian">{te ? "క్రైస్తవ — తెగ, చర్చి" : "Christian — denomination and church"}</option>
                <option value="Other">{te ? "ఇతర సంప్రదాయం" : "Other tradition"}</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="biodata-profile-id">
                <Zap aria-hidden="true" className="mr-1 inline-block h-3.5 w-3.5 align-text-bottom" /> {te ? "ప్రొఫైల్ IDతో వివరాలు నింపండి" : "Fill from profile ID"}
              </label>
              <div className="flex gap-2">
                <input
                  id="biodata-profile-id"
                  type="text"
                  placeholder={te ? "ప్రొఫైల్ ID" : "Profile ID"}
                  value={profileId}
                  onChange={(e) => { lookupVersion.current++; setLoading(false); setProfileId(e.target.value.toUpperCase()); setLookupMessage(null); }}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs font-mono font-bold focus:border-maroon outline-none uppercase"
                />
                <button
                  type="button"
                  onClick={() => fetchProfile(profileId)}
                  disabled={loading || downloading}
                  className="px-3.5 py-2 rounded-xl maroon-gradient text-white font-bold text-xs hover:brightness-105 transition shrink-0"
                >
                  {loading ? "…" : te ? "వివరాలు నింపండి" : "Load details"}
                </button>
              </div>
              {lookupMessage && <p role="status" aria-live="polite" aria-label={te ? "ప్రొఫైల్ వెతుకుడు స్టేటస్" : "Profile lookup status"} className={`mt-1 text-[11px] font-semibold ${lookupMessage.ok ? "text-emerald-700" : "text-rose-700"}`}>{lookupMessage.text}</p>}
            </div>


            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1" htmlFor="biodata-theme">
                <Palette aria-hidden="true" className="mr-1 inline-block h-3.5 w-3.5 align-text-bottom" /> {te ? "డిజైన్ థీమ్" : "Design theme"}
              </label>
              <select
                id="biodata-theme"
                value={selectedTheme.id}
                onChange={(e) => setSelectedTheme(THEMES.find((t) => t.id === e.target.value) || THEMES[0])}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-800 focus:border-maroon outline-none bg-white"
              >
                {THEMES.map((t) => (
                  <option key={t.id} value={t.id}>
                    {te ? t.nameTe : t.nameEn}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                <ImageIcon aria-hidden="true" className="mr-1 inline-block h-3.5 w-3.5 align-text-bottom" /> {te ? "ఐచ్ఛిక ఫోటో" : "Optional photo"}
              </label>
              <button
                type="button"
                onClick={() => photoInputRef.current?.click()}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100 text-xs font-bold text-center"
              >
                <Upload aria-hidden="true" className="mr-1 inline-block h-3.5 w-3.5 align-text-bottom" />
                {te ? "ఫోటో అప్‌లోడ్ చేయండి" : "Upload photo"}
              </button>
              <input aria-label={te ? "ఫోటో ఎంచుకోండి" : "Choose photo"} ref={photoInputRef} type="file" accept="image/*" className="hidden" onChange={handlePhotoUpload} />
            </div>
          </div>
        </div>

        {/* ================= EDIT FORM ACCORDION (WHEN EDITING) ================= */}
        {isEditing && (
          <div className="bg-white rounded-3xl p-5 sm:p-7 shadow-md border border-gold/40 space-y-4 animate-fade">
            <h2 className="text-base font-black text-maroon border-b border-slate-100 pb-2">
              <FileText aria-hidden="true" className="mr-1 inline-block h-3.5 w-3.5 align-text-bottom" /> {te ? "బయోడేటా వివరాలను ఎడిట్ చేయండి" : "Edit biodata details"}
            </h2>
            {/* This panel edits the document in front of you and saves nothing. It used
                to look like a form, so a member could type twenty fields, print, and
                lose every one. It now says what it is and points at the page that
                does save, with a link per field that is still empty. */}
            <div className="rounded-2xl border border-amber-300 bg-amber-50 p-3 text-xs space-y-1.5">
              <p className="font-bold text-amber-900">
                {te
                  ? "ఇక్కడ మార్చినవి ఈ డాక్యుమెంట్‌కు మాత్రమే — సేవ్ అవ్వవు. శాశ్వతంగా ఉండాలంటే మీ ఖాతా పేజీలో నింపండి."
                  : "Changes here are for this document only and are not saved. To keep them, fill them on your account page."}
              </p>
              {(() => {
                const links = [
                  { key: "full_name", dataKey: "fullName", te: "పూర్తి పేరు", en: "Full name" },
                  { key: "dob", dataKey: "dob", te: "పుట్టిన తేదీ", en: "Date of birth" },
                  { key: "height", dataKey: "height", te: "ఎత్తు", en: "Height" },
                  { key: "education", dataKey: "education", te: "విద్య", en: "Education" },
                  { key: "job", dataKey: "job", te: "ఉద్యోగం", en: "Occupation" },
                  { key: "salary", dataKey: "salary", te: "వార్షిక ఆదాయం", en: "Annual income" },
                  { key: "gothram", dataKey: "gothram", te: "గోత్రం", en: "Gothram" },
                  { key: "star", dataKey: "star", te: "నక్షత్రం", en: "Nakshatram" },
                  { key: "rasi", dataKey: "rasi", te: "రాశి", en: "Rasi" },
                  { key: "native_place", dataKey: "nativePlace", te: "సొంత ఊరు", en: "Native place" },
                  { key: "properties", dataKey: "properties", te: "స్థిరాస్తులు / భూములు", en: "Property / land" },
                  { key: "address", dataKey: "address", te: "చిరునామా", en: "Address" },
                  { key: "house_name", dataKey: "houseName", te: "ఇంటిపేరు", en: "House / family name" },
                  { key: "contact_person", dataKey: "contactPerson", te: "సంప్రదింపు వ్యక్తి", en: "Contact person" },
                  // The religion fields belong here too, but only for the member whose
                  // religion they are: a link is still the page asking for the answer.
                  ...(religionFieldsVisible(religion, data).muslim
                    ? [
                        { key: "islamic_sect", dataKey: "islamicSect", te: "ఫిర్కా / శాఖ", en: "Sect" },
                        { key: "islamic_jamath", dataKey: "islamicJamath", te: "జమాత్", en: "Jamath" },
                        { key: "namaz_status", dataKey: "namazStatus", te: "నమాజ్ / దీన్ ఆచరణ", en: "Prayer / faith practice" },
                      ]
                    : []),
                  ...(religionFieldsVisible(religion, data).christian
                    ? [
                        { key: "christian_denomination", dataKey: "christianDenomination", te: "క్రైస్తవ తెగ", en: "Denomination" },
                        { key: "church_name", dataKey: "churchName", te: "చర్చి పేరు", en: "Church name" },
                        { key: "baptism_status", dataKey: "baptismStatus", te: "బాప్టిజం స్థితి", en: "Baptism status" },
                      ]
                    : []),
                ].filter((link) => !String((data as Record<string, unknown>)[link.dataKey] || "").trim());
                if (!links.length) return null;
                return <p className="text-amber-900">
                  <span className="font-bold">{te ? "ఇంకా ఖాళీగా ఉన్నవి: " : "Still empty: "}</span>
                  {links.map((link, index) => (
                    <span key={link.key}>
                      {index ? " · " : ""}
                      <a className="underline font-bold text-maroon" href={`/me#me-${link.key}`}>{te ? link.te : link.en}</a>
                    </span>
                  ))}
                </p>;
              })()}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4 text-xs">
              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "పూర్తి పేరు" : "Full name"}</label>
                <input aria-label={te ? "పూర్తి పేరు" : "Full name"}
                  ref={nameInputRef}
                  type="text"
                  required
                  aria-invalid={nameError ? true : undefined}
                  aria-describedby={nameError ? "biodata-name-error" : undefined}
                  value={data.fullName}
                  onChange={(e) => {
                    setData({ ...data, fullName: e.target.value });
                    if (nameError && e.target.value.trim()) setNameError("");
                  }}
                  className={`w-full p-2 border rounded-xl${nameError ? " border-red-500" : ""}`}
                />
                {nameError && (
                  <p id="biodata-name-error" role="alert" className="mt-1 text-[11px] font-bold text-red-700">
                    {nameError}
                  </p>
                )}
              </div>
              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "పుట్టిన తేదీ" : "Date of birth"}</label>
                <input aria-label={te ? "పుట్టిన తేదీ" : "Date of birth"}
                  type="text"
                  value={data.dob}
                  onChange={(e) => setData({ ...data, dob: e.target.value })}
                  className="w-full p-2 border rounded-xl"
                />
              </div>
              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "పుట్టిన సమయం" : "Time of birth"}</label>
                <input aria-label={te ? "పుట్టిన సమయం" : "Time of birth"}
                  type="text"
                  value={data.tob}
                  onChange={(e) => setData({ ...data, tob: e.target.value })}
                  className="w-full p-2 border rounded-xl"
                />
              </div>
              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "ఎత్తు" : "Height"}</label>
                <input aria-label={te ? "ఎత్తు" : "Height"}
                  type="text"
                  value={data.height}
                  onChange={(e) => setData({ ...data, height: e.target.value })}
                  className="w-full p-2 border rounded-xl"
                />
              </div>

              {/* Religion Specific Form Fields */}
              {religion === "Hindu" && (
                <>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "కులం" : "Community"}</label>
                    <input aria-label={te ? "కులం" : "Community"}
                      type="text"
                      value={data.caste}
                      onChange={(e) => setData({ ...data, caste: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "ఉపకులం" : "Sub-community"}</label>
                    <input aria-label={te ? "ఉపకులం" : "Sub-community"}
                      type="text"
                      value={data.subCaste}
                      onChange={(e) => setData({ ...data, subCaste: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "గోత్రం" : "Gothram"}</label>
                    <input aria-label={te ? "గోత్రం" : "Gothram"}
                      type="text"
                      value={data.gothram}
                      onChange={(e) => setData({ ...data, gothram: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "నక్షత్రం" : "Nakshatra"}</label>
                    <input aria-label={te ? "నక్షత్రం" : "Nakshatra"}
                      type="text"
                      value={data.star}
                      onChange={(e) => setData({ ...data, star: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "రాశి" : "Moon sign"}</label>
                    <input aria-label={te ? "రాశి" : "Moon sign"}
                      type="text"
                      value={data.rasi}
                      onChange={(e) => setData({ ...data, rasi: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                </>
              )}

              {religion === "Muslim" && (
                <>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "ఫిర్కా / శాఖ" : "Sect / maslak"}</label>
                    <input aria-label={te ? "ఫిర్కా / శాఖ" : "Sect / maslak"}
                      type="text"
                      value={data.islamicSect}
                      onChange={(e) => setData({ ...data, islamicSect: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "జమాత్ / శాఖ" : "Jamath / community"}</label>
                    <input aria-label={te ? "జమాత్ / శాఖ" : "Jamath / community"}
                      type="text"
                      value={data.islamicJamath}
                      onChange={(e) => setData({ ...data, islamicJamath: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "నమాజ్ / దీన్ ఆచరణ" : "Prayer / faith practice"}</label>
                    <input aria-label={te ? "నమాజ్ / దీన్ ఆచరణ" : "Prayer / faith practice"}
                      type="text"
                      value={data.namazStatus}
                      onChange={(e) => setData({ ...data, namazStatus: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                </>
              )}

              {religion === "Christian" && (
                <>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "తెగ / డినామినేషన్" : "Denomination"}</label>
                    <input aria-label={te ? "తెగ / డినామినేషన్" : "Denomination"}
                      type="text"
                      value={data.christianDenomination}
                      onChange={(e) => setData({ ...data, christianDenomination: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "చర్చి పేరు" : "Church / parish"}</label>
                    <input aria-label={te ? "చర్చి పేరు" : "Church / parish"}
                      type="text"
                      value={data.churchName}
                      onChange={(e) => setData({ ...data, churchName: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">{te ? "బాప్టిజం / విశ్వాస స్టేటస్" : "Baptism / faith status"}</label>
                    <input aria-label={te ? "బాప్టిజం / విశ్వాస స్టేటస్" : "Baptism / faith status"}
                      type="text"
                      value={data.baptismStatus}
                      onChange={(e) => setData({ ...data, baptismStatus: e.target.value })}
                      className="w-full p-2 border rounded-xl"
                    />
                  </div>
                </>
              )}

              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "విద్య" : "Education"}</label>
                <input aria-label={te ? "విద్య" : "Education"}
                  type="text"
                  value={data.education}
                  onChange={(e) => setData({ ...data, education: e.target.value })}
                  className="w-full p-2 border rounded-xl"
                />
              </div>
              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "ఉద్యోగం / హోదా" : "Job / title"}</label>
                <input aria-label={te ? "ఉద్యోగం / హోదా" : "Job / title"}
                  type="text"
                  value={data.job}
                  onChange={(e) => setData({ ...data, job: e.target.value })}
                  className="w-full p-2 border rounded-xl"
                />
              </div>
              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "వార్షిక ఆదాయం" : "Annual income"}</label>
                <input aria-label={te ? "వార్షిక ఆదాయం" : "Annual income"}
                  type="text"
                  value={data.salary}
                  onChange={(e) => setData({ ...data, salary: e.target.value })}
                  className="w-full p-2 border rounded-xl"
                />
              </div>
              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "తండ్రి పేరు / ఉద్యోగం" : "Father's name / occupation"}</label>
                <input aria-label={te ? "తండ్రి పేరు / ఉద్యోగం" : "Father's name / occupation"}
                  type="text"
                  value={data.fatherName}
                  onChange={(e) => setData({ ...data, fatherName: e.target.value })}
                  className="w-full p-2 border rounded-xl"
                />
              </div>
              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "తల్లి పేరు / ఉద్యోగం" : "Mother's name / occupation"}</label>
                <input aria-label={te ? "తల్లి పేరు / ఉద్యోగం" : "Mother's name / occupation"}
                  type="text"
                  value={data.motherName}
                  onChange={(e) => setData({ ...data, motherName: e.target.value })}
                  className="w-full p-2 border rounded-xl"
                />
              </div>
              <div>
                <label className="font-bold text-slate-700 block mb-1">{te ? "సంప్రదింపు ఫోన్ నంబర్" : "Contact phone number"}</label>
                <input aria-label={te ? "సంప్రదింపు ఫోన్ నంబర్" : "Contact phone number"}
                  type="text"
                  value={data.phone}
                  onChange={(e) => setData({ ...data, phone: e.target.value })}
                  className="w-full p-2 border rounded-xl"
                />
              </div>
            </div>
          </div>
        )}

        {/* ================= BIODATA CANVAS (PIXEL-PERFECT HD JPG TARGET) ================= */}
        <p id="biodata-preview-help" className="text-sm leading-6 text-slate-600">{te ? "పూర్తి document ప్రివ్యూ, మీ స్క్రీన్‌కు సరిపోయేలా చిన్నదిగా చూపించబడింది. వివరాలు చదవడానికి లేదా మార్చడానికి Edit details తెరవండి. డౌన్‌లోడ్‌లో పూర్తి సైజు డాక్యుమెంట్ ఉంటుంది." : "Full document preview, scaled down to fit your screen. Open Edit details to read or change fields. The download contains the full-size document."}</p>
        <div ref={previewHostRef} className="biodata-preview-host" role="region" aria-label={te ? "బయోడేటా డాక్యుమెంట్ ప్రివ్యూ" : "Biodata document preview"} aria-describedby="biodata-preview-help" tabIndex={0}>
          {/* Nothing is painted in the reserved space until the fit is measured.
              Say so, in the same reserved box, so a slow or failed hydration is
              not an unexplained blank band. Absolutely positioned: it adds no
              height, so the page does not move when it is replaced. */}
          {previewFit.height === 0 && (
            <p className="biodata-preview-placeholder" role="status">
              {te ? "ప్రివ్యూ సిద్ధమవుతోంది…" : "Preparing the preview…"}
            </p>
          )}
          {/* With scripting off neither the fit nor the JPG export can run, so
              "preparing" would be a promise that never lands and pointing at
              the download would point at a disabled button. Say what is true. */}
          <noscript>
            <style>{`.biodata-preview-placeholder{display:none}`}</style>
            <p className="biodata-preview-noscript">
              {te
                ? "ప్రివ్యూ మరియు JPG డౌన్‌లోడ్ కోసం JavaScript అవసరం. వాటిని ఉపయోగించడానికి బ్రౌజర్‌లో JavaScript ఆన్ చేయండి."
                : "This preview and the JPG download need JavaScript. Turn it on in your browser to use them."}
            </p>
          </noscript>
          <div
            className="biodata-preview-scaled"
            /* Before the fit is measured the wrapper holds the 800px canvas at
               scale 1, which on a phone paints the top 46% of the document at
               full size inside a 366px box and then snaps to fit. The server
               HTML cannot know the host width, so it paints nothing until the
               first measurement lands instead of painting the wrong size. */
            data-preview-ready={previewFit.height > 0 ? "true" : "false"}
            style={{ transform: `scale(${previewFit.scale})`, width: 800, height: previewFit.height || undefined }}
          >
          <div
            ref={canvasRef}
            data-biodata-canvas="true"
            id="biodata-canvas"
            className={`w-[800px] min-w-[800px] mx-auto rounded-3xl ${selectedTheme.canvasBg} border-4 ${selectedTheme.border} p-8 shadow-2xl text-slate-900 transition-all space-y-6 relative overflow-hidden [overflow-wrap:anywhere]`}
          >
            {/* Faith copy is explicit; decorative font glyphs are not required for export. */}
            {/* 1. Auspicious Top Header Banner */}
            <div className="text-center pb-4 border-b-2 border-dashed border-amber-300/80">
              <div className="flex items-center justify-center gap-2 mb-1">
                <span lang={te ? "te-IN" : "en-IN"} className="text-xs sm:text-sm font-bold tracking-widest text-amber-950 font-mono">
                  {headerText}
                </span>
              </div>

              {/* Title Badge */}
              <div className={`inline-block mt-1 px-8 py-2 rounded-full ${selectedTheme.headerBg} shadow-sm font-black text-sm tracking-wider uppercase`}>
                {biodataTitle}
              </div>
            </div>

            {/* 2. Photo & Key Identity Strip */}
            <div className="flex items-center gap-6 pb-4 border-b border-slate-200">
              {/* Photo with Luxury Frame */}
              <div className="relative shrink-0">
                <div className={`w-32 h-40 rounded-2xl overflow-hidden border-2 ${selectedTheme.frameBorder} shadow-md bg-white p-1`}>
                  {data.photoUrl ? (
                    <Image src={data.photoUrl} alt={data.fullName ? (te ? `${data.fullName} ప్రొఫైల్ ఫోటో` : `${data.fullName} profile photo`) : (te ? "ప్రొఫైల్ ఫోటో" : "Profile photo")} width={128} height={160} unoptimized className="w-full h-full object-cover rounded-xl" />
                  ) : (
                    <div className="w-full h-full rounded-xl bg-slate-100 text-slate-500 flex flex-col items-center justify-center gap-2 text-center text-xs font-semibold" aria-label={te ? "ప్రొఫైల్ ఫోటో జోడించలేదు" : "No profile photo added"}>
                      <ImageIcon aria-hidden="true" className="h-8 w-8" />
                      <span>{te ? "ఫోటో జోడించలేదు" : "Photo not added"}</span>
                    </div>
                  )}
                </div>
                <span className="absolute -bottom-2 -right-2 bg-slate-700 text-white text-[10px] font-bold px-2 py-0.5 rounded-full shadow border border-white">
                  {te ? "వివరాలు వెరిఫై అవ్వలేదు" : "Details not verified"}
                </span>
              </div>

              {/* Name & Quick Badges */}
              <div className="min-w-0 flex-1 space-y-2">
                <div className="flex items-start justify-between gap-3">
                  <h2 className={`min-w-0 flex-1 text-2xl font-black ${selectedTheme.accent} tracking-tight whitespace-normal [overflow-wrap:anywhere]`}>{fixedField(data.fullName)}</h2>
                  <span className="shrink-0 font-mono text-xs font-black bg-amber-50 text-maroon border border-gold/40 px-3 py-1 rounded-xl shadow-xs">
                    ID: {fixedField(documentProfileId)}
                  </span>
                </div>

                <div className="flex flex-wrap gap-2 pt-1">
                  {(religion === "Muslim" || religion === "Christian" || displayBiodataField(data.caste) || displayBiodataField(data.subCaste)) && <span className={`px-3 py-1 rounded-full text-xs font-bold ${selectedTheme.pill}`}>
                    {religion === "Muslim" ? "Muslim" : religion === "Christian" ? "Christian" : `${pairText(displayBiodataField(data.caste), displayBiodataField(data.subCaste))}`}
                  </span>}
                  {(data.dob || displayBiodataField(data.height)) && <span className={`px-3 py-1 rounded-full text-xs font-bold ${selectedTheme.pill}`}>
                    <CalendarDays aria-hidden="true" className="mr-1 inline-block h-3 w-3" /> {joinedBiodataFields(data.dob, displayBiodataField(data.height))}
                  </span>}
                  {biodataMaritalStatus && <span className={`px-3 py-1 rounded-full text-xs font-bold ${selectedTheme.pill}`}>
                    {te ? "వైవాహిక స్థితి" : "Marital status"}: {biodataMaritalStatus}
                  </span>}
                  {(displayBiodataField(data.education) || displayBiodataField(data.educationDetail)) && <span className={`px-3 py-1 rounded-full text-xs font-bold ${selectedTheme.pill}`}>
                    <GraduationCap aria-hidden="true" className="mr-1 inline-block h-3 w-3" /> {joinedBiodataFields(displayBiodataField(data.education), displayBiodataField(data.educationDetail))}
                  </span>}
                  {displayBiodataField(data.diet) && <span className={`px-3 py-1 rounded-full text-xs font-bold ${selectedTheme.pill}`}>
                    {te ? "ఆహార అలవాటు" : "Diet"}: {displayBiodataField(data.diet)}
                  </span>}
                  {displayBiodataField(data.job) && <span className={`px-3 py-1 rounded-full text-xs font-bold ${selectedTheme.pill}`}>
                    <BriefcaseBusiness aria-hidden="true" className="mr-1 inline-block h-3 w-3" /> {displayBiodataField(data.job)}
                  </span>}
                </div>

                <div className="text-xs text-slate-700 font-medium pt-1 flex items-center justify-between">
                  <span>{displayBiodataField(data.company) && <><Building2 aria-hidden="true" className="mr-1 inline-block h-3 w-3" /> <b className="text-slate-900">{displayBiodataField(data.company)}</b></>}{displayBiodataField(data.company) && displayBiodataField(data.workLocation) ? " · " : ""}{displayBiodataField(data.workLocation) && <><MapPin aria-hidden="true" className="mr-1 inline-block h-3 w-3" /> {displayBiodataField(data.workLocation)}</>}</span>
                  {displayBiodataField(data.salary) && <span className="text-emerald-700 font-black"><Wallet aria-hidden="true" className="mr-1 inline-block h-3 w-3" /> {displayBiodataField(data.salary)}</span>}
                </div>
              </div>
            </div>

            {/* 3. Section 1: Community / Astrology / Deen Details */}
            <div className="space-y-3 pb-4 border-b border-slate-200">
              {religion === "Muslim" ? (
                <>
                  <h3 className={`text-xs font-black ${selectedTheme.accent} uppercase tracking-wider flex items-center gap-1.5`}>
                    <span>{te ? "ఇస్లామిక్ మరియు సమాజం వివరాలు" : "Islamic and community details"}</span>
                  </h3>
                  <div className="grid grid-cols-3 gap-y-2 gap-x-4 text-xs bg-emerald-50/50 p-3 rounded-2xl border border-emerald-200">
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "ఫిర్కా / శాఖ" : "Sect / maslak"}</span>
                      <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.islamicSect))}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "జమాత్ / శాఖ" : "Jamath"}</span>
                      <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.islamicJamath))}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "నమాజ్ / దీన్ స్టేటస్" : "Prayer / faith practice"}</span>
                      <span className="font-bold text-emerald-800">{fixedField(displayBiodataField(data.namazStatus))}</span>
                    </div>
                  </div>
                </>
              ) : religion === "Christian" ? (
                <>
                  <h3 className={`text-xs font-black ${selectedTheme.accent} uppercase tracking-wider flex items-center gap-1.5`}>
                    <span>{te ? "క్రైస్తవ తెగ మరియు చర్చి వివరాలు" : "Christian denomination and church"}</span>
                  </h3>
                  <div className="grid grid-cols-3 gap-y-2 gap-x-4 text-xs bg-indigo-50/50 p-3 rounded-2xl border border-indigo-200">
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "తెగ / డినామినేషన్" : "Denomination"}</span>
                      <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.christianDenomination))}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "చర్చి పేరు / ప్లేస్" : "Church / parish"}</span>
                      <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.churchName))}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "బాప్టిజం స్టేటస్" : "Baptism status"}</span>
                      <span className="font-bold text-indigo-900">{fixedField(displayBiodataField(data.baptismStatus))}</span>
                    </div>
                  </div>
                </>
              ) : religion === "Hindu" ? (
                <>
                  <h3 className={`text-xs font-black ${selectedTheme.accent} uppercase tracking-wider flex items-center gap-1.5`}>
                    <span>{te ? "సమాజం మరియు జ్యోతిష వివరాలు" : "Community and horoscope details"}</span>
                  </h3>
                  <p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-[10px] leading-5 text-amber-950">
                    {te ? "క్రింది వివరాలు profile owner ఎంటర్ చేసిన references మాత్రమే; పూర్తి లేదా verify అయిన జాతకం కాదు. అసలైన డాక్యుమెంట్‌ను స్వతంత్రంగా చెక్ చేయండి." : "These are profile-owner-entered references only, not a complete or verified horoscope. Review any original document independently."}
                  </p>
                  <div className="grid grid-cols-3 gap-y-2 gap-x-4 text-xs bg-amber-50/40 p-3 rounded-2xl border border-gold/30">
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "కులం / ఉపకులం" : "Community / sub-community"}</span>
                      <span className="font-bold text-slate-900">{fixedPair(displayBiodataField(data.caste), displayBiodataField(data.subCaste))}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "గోత్రం" : "Gothram"}</span>
                      <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.gothram))}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "నక్షత్రం" : "Nakshatra"}</span>
                      <span className="font-bold text-maroon">{fixedField(displayBiodataField(data.star))}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "రాశి" : "Moon sign"}</span>
                      <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.rasi))}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "లగ్నం" : "Ascendant"}</span>
                      <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.lagnam))}</span>
                    </div>
                    <div>
                      <span className="text-slate-500 font-medium block">{te ? "కుజ దోషం (owner-entered reference)" : "Manglik status (owner-entered reference)"}</span>
                      <span className="font-bold text-emerald-800">{fixedField(displayBiodataField(data.dosham))}</span>
                    </div>
                  </div>
                </>
              ) : religion === "Other" ? (
                <div className="text-xs">
                  <h3 className={`font-bold ${selectedTheme.accent}`}>{te ? "సమాజం" : "Community"}</h3>
                  <p>{fixedPair(displayBiodataField(data.caste), displayBiodataField(data.subCaste))}</p>
                </div>
              ) : null}
            </div>

            {/* 4. Section 2: విద్య, ఉద్యోగం & కుటుంబ వివరాలు (Career & Family Details) */}
            <div className="space-y-3 pb-4 border-b border-slate-200">
              <h3 className={`text-xs font-black ${selectedTheme.accent} uppercase tracking-wider flex items-center gap-1.5`}>
                <UsersRound aria-hidden="true" className="h-4 w-4" /> <span>{te ? "కుటుంబ నేపథ్యం మరియు ఆస్తులు" : "Family background and assets"}</span>
              </h3>
              <div className="grid grid-cols-2 gap-y-2.5 gap-x-6 text-xs">
                <div className="flex justify-between border-b border-slate-100 pb-1">
                  <span className="text-slate-500 font-medium">{te ? "తండ్రి పేరు / ఉద్యోగం" : "Father's name / occupation"}</span>
                  <span className="font-bold text-slate-900">{fixedField(joinedBiodataFields(data.fatherName, displayBiodataField(data.fatherOccupation)))}</span>
                </div>
                <div className="flex justify-between border-b border-slate-100 pb-1">
                  <span className="text-slate-500 font-medium">{te ? "తల్లి పేరు / ఉద్యోగం" : "Mother's name / occupation"}</span>
                  <span className="font-bold text-slate-900">{fixedField(joinedBiodataFields(data.motherName, displayBiodataField(data.motherOccupation)))}</span>
                </div>
                <div className="flex justify-between border-b border-slate-100 pb-1">
                  <span className="text-slate-500 font-medium">{te ? "తోబుట్టువులు" : "Siblings"}</span>
                  <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.siblings))}</span>
                </div>
                <div className="flex justify-between border-b border-slate-100 pb-1">
                  <span className="text-slate-500 font-medium">{te ? "ఇంటిపేరు" : "House / family name"}</span>
                  <span className="font-bold text-slate-900">{displayBiodataField(data.houseName) || "-"}</span>
                </div>
                <div>
                  <span className="text-slate-500 font-medium">{te ? "సొంత ఊరు" : "Native place"}</span>
                  <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.nativePlace))}</span>
                </div>
                <div className="flex justify-between border-b border-slate-100 pb-1 col-span-2">
                  <span className="text-slate-500 font-medium">{te ? "స్థిరాస్తులు / భూములు" : "Property / land"}</span>
                  <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.properties))}</span>
                </div>
              </div>
            </div>

            {/* 5. Section 3: సంప్రదించవలసిన వివరాలు (Contact Details) */}
            <div className="space-y-2 pb-4 border-b border-slate-200">
              <h3 className={`text-xs font-black ${selectedTheme.accent} uppercase tracking-wider flex items-center gap-1.5`}>
                <Phone aria-hidden="true" className="h-4 w-4" /> <span>{te ? "సంప్రదింపు వివరాలు" : "Contact information"}</span>
              </h3>
              <div className="grid grid-cols-2 gap-y-2 gap-x-6 text-xs bg-slate-50 p-3 rounded-2xl border border-slate-200">
                <div>
                  <span className="text-slate-500 font-medium block">{te ? "సంప్రదించవలసిన వ్యక్తి" : "Contact person"}</span>
                  <span className="font-bold text-slate-900">{fixedField(joinedBiodataFields(data.contactPerson, data.phone))}</span>
                </div>
                <div>
                  <span className="text-slate-500 font-medium block">{te ? "చిరునామా" : "Address"}</span>
                  <span className="font-bold text-slate-900">{fixedField(displayBiodataField(data.address))}</span>
                </div>
              </div>
            </div>

            {/* ================= 6. THE TROJAN HORSE VIRAL FOOTER (MANA VIVAHA VERIFICATION BAR) ================= */}
            <div className="bg-gradient-to-r from-amber-100/90 via-amber-50 to-amber-100/90 border-2 border-gold/60 rounded-2xl p-4 flex items-center justify-between gap-4 shadow-sm">
              <div className="space-y-1 min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <LinkIcon aria-hidden="true" className="h-4 w-4" />
                  <span className="font-black text-xs text-maroon uppercase tracking-wide">
                    {te ? "మన వివాహ (Mana Vivaha) — ప్రొఫైల్ లింక్" : "Mana Vivaha (మన వివాహ) — Profile link"}
                  </span>
                </div>
                <p className="text-[11px] text-slate-700 font-medium leading-relaxed telugu">
                  {documentProfileId
                    ? (te
                      ? <>ప్రొఫైల్ వివరాల కోసం <b>QR కోడ్ స్కాన్ చేయండి</b> లేదా <b>{SITE_CONFIG.domain}/search/{documentProfileId}</b> చూడండి. వివరాలు సభ్యులు అందించినవి; స్వతంత్రంగా వెరిఫై అవ్వలేదు.</>
                      : <>Scan the <b>QR code</b> or visit <b>{SITE_CONFIG.domain}/search/{documentProfileId}</b> to view the profile. Details are member-submitted and not independently verified.</>)
                    : (te
                      ? <>QR కోడ్ కోసం Profile IDతో వివరాలు లోడ్ చేయండి. బయోడేటా వివరాలు స్వతంత్రంగా వెరిఫై అవ్వలేదు.</>
                      : <>Load profile details to add its QR code. Biodata details are not independently verified.</>)}
                </p>
                <div className="text-[10px] text-slate-500 font-bold pt-0.5">
                  {te ? "పరిచయం ముందుగా సభ్యులు ఇచ్చిన వివరాలను స్వతంత్రంగా కన్ఫర్మ్ చేసుకోండి." : "Verify member-submitted details independently before making contact."}
                </div>
              </div>

              {/* Dynamic Scannable QR Code */}
              <div className="shrink-0 text-center bg-white p-1.5 rounded-xl border border-gold/50 shadow-xs">
                {qrDataUrl ? (
                  <Image src={qrDataUrl} alt={te ? "QR కోడ్ స్కాన్ చేయండి" : "Scan the QR code"} width={80} height={80} unoptimized className="w-20 h-20" />
                ) : (
                  <div className="w-20 h-20 bg-slate-100 flex items-center justify-center text-xs">QR</div>
                )}
                <span className="text-[9px] font-extrabold text-maroon block mt-0.5">{qrDataUrl ? (te ? "చూడటానికి స్కాన్ చేయండి" : "SCAN TO VIEW") : (te ? "PROFILE ID యాడ్ చేయండి" : "ADD PROFILE ID")}</span>
              </div>
            </div>
          </div>
          </div>
        </div>
      </div>
    </div>
  );
}
