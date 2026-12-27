"use client";
/**
 * 👁️ /search/[id] — PROFILE VIEW (WAVE 9 rewrite)
 * ===============================================
 * 🐞 FIXES (mundu unna bugs):
 *   • Removed the legacy hard-coded sample profile fallback — unknown IDs stay unavailable
 *   • "Number Chudu 1 Credit" button — kani backend aa number eppudu ivvadu (fake promise)
 *   • Credit locally deduct ayyedi (server ki telidu) → balance mismatch
 *   • ✅ Real /api/search/{id} data, honest 404s, consent-based contact access,
 *     and working block/report actions.
 */
import Tilt3D from "@/components/Tilt3D";
import SceneStage from "@/components/SceneStage";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "@/components/LocaleLink";
import { Baby, Ban, BriefcaseBusiness, CalendarDays, Check, FileText, Flag, GraduationCap, Heart, IdCard, Landmark, LoaderCircle, Lock, LockKeyhole, LogIn, MapPin, MessageCircle, Plane, Ruler, Salad, ScanFace, ShieldCheck, Star, type LucideIcon, UserRound, UsersRound, Wallet, Zap } from "lucide-react";
import { useParams } from "next/navigation";
import { ProfileSkeleton } from "@/components/Skeletons";
import AuthGate from "@/components/AuthGate";
import StatusText from "@/components/StatusText";
import { apiDisplayMessage, apiGet, apiPost, authHeaders } from "@/lib/api";
import { contactQrSvg } from "@/lib/qr";
import { isExplicitTrue } from "@/lib/explicit-truth.mjs";
import { firstName } from "@/lib/names";
import { profileName } from "./profile-name.mjs";
import { profileDisplayName, profileIdentifiedBy } from "@/lib/profile-identity.mjs";
import { useLang } from "@/lib/lang";
import { useSession } from "@/lib/auth";
import { SITE_CONFIG } from "@/lib/site-config";
import { isNeverMarriedStatus, stateFullName } from "@/lib/telugu-data";
import { subcommunityLabel } from "@/lib/subcommunity-labels";
import ProfileRail from "@/components/ProfileRail";
import QuickUnlockModal from "@/components/QuickUnlockModal";
import WhatsAppProposalModal from "@/components/WhatsAppProposalModal";
import VoiceBiodataPlayer from "@/components/VoiceBiodataPlayer";
import RequestCoach from "@/components/RequestCoach";
import ProfileInsights from "@/components/ProfileInsights";
import RequestTimeline from "@/components/RequestTimeline";
import PrivatePhotoAccessCard from "@/components/PrivatePhotoAccessCard";

import "./workspace.css";

type Row = Record<string, any>;

// 🛡️ P0 FIX: printBiodata() builds a raw HTML string from user-submitted
// profile fields (full_name, about_myself, company, education_detail, ...)
// and injects it via document.write() into a new same-origin window — React's
// JSX auto-escaping does NOT apply here since it's manual string interpolation.
// Without escaping, a profile registered with e.g. full_name containing
// "<script>...</script>" would execute attacker JS in a window that has
// window.opener access back into this origin (incl. localStorage["tsap_token"]
// — full account takeover for anyone who clicks "Print Biodata" on a
// malicious profile). Escape every interpolated value before use.
function escapeHtml(value: unknown): string {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// Optional self-declared facts: translated display labels; unknown values stay hidden.
function dietLabel(value: unknown, te: boolean): string {
  const v = String(value ?? "").trim().toLowerCase();
  if (v === "vegetarian") return te ? "శాఖాహారం" : "Vegetarian";
  if (v === "non-vegetarian") return te ? "మాంసాహారం" : "Non-vegetarian";
  return String(value ?? "");
}

function profileForLabel(value: unknown, te: boolean): string {
  const v = String(value ?? "").trim().toLowerCase();
  if (v === "self") return te ? "నా కోసం నేనే" : "Myself";
  if (v === "parents") return te ? "తల్లిదండ్రులు" : "Parents";
  return String(value ?? "");
}

const REPORT_REASONS = [
  { v: "fake_profile", en: "Fake profile", te: "నకిలీ ప్రొఫైల్" },
  { v: "advance_money", en: "Asked for advance money", te: "ముందు డబ్బు అడిగారు" },
  { v: "harassment", en: "Harassment or abusive language", te: "వేధింపు / అసభ్య మాటలు" },
  { v: "wrong_photo", en: "Incorrect photo", te: "ఫోటో సరికాదు" },
  { v: "already_married", en: "Marital status not disclosed", te: "వైవాహిక స్టేటస్ చెప్పలేదు" },
  { v: "spam", en: "Spam or advertising", te: "స్పామ్ / ప్రకటనలు" },
  { v: "other", en: "Other", te: "ఇతర" },
];

export default function ProfileView() {
  const { lang } = useLang();
  const te = lang === "te";
  const localizedApiMessage = (payload: unknown, fallbackTe: string, fallbackEn: string) => {
    const record = payload && typeof payload === "object" && !Array.isArray(payload)
      ? payload as Record<string, unknown>
      : {};
    return apiDisplayMessage({ ...record, message_en: record.message_en || fallbackEn }, te, te ? fallbackTe : fallbackEn);
  };
  const params = useParams();
  const idFromUrl = String(params?.id || "").toUpperCase();
  const [searchId, setSearchId] = useState(idFromUrl);
  const [data, setData] = useState<Row | null>(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [sending, setSending] = useState(false);
  const interestBusy = useRef(false);
  const safetyBusy = useRef(false);
  const [safetyPending, setSafetyPending] = useState(false);
  const [safetyPrompt, setSafetyPrompt] = useState<"" | "block" | "report">("");
  const [reportCategory, setReportCategory] = useState("");
  const [reportDetail, setReportDetail] = useState("");
  const [duplicateRequest, setDuplicateRequest] = useState(false);
  const profileGeneration = useRef(0);
  const [savedNow, setSavedNow] = useState(false);
  const { tsapId: shortlistOwner, authenticated: shortlistAuthenticated, ready: shortlistSessionReady } = useSession();
  const myTsapId = shortlistAuthenticated ? shortlistOwner : "";
  const [shortlistLoaded, setShortlistLoaded] = useState(false);
  const [shortlistError, setShortlistError] = useState(false);
  const [shortlistAttempt, setShortlistAttempt] = useState(0);
  const [shortlistSaving, setShortlistSaving] = useState(false);
  const loadedProfileId = String(data?.profile?.tsap_id || "").trim().toUpperCase();
  const shortlistKey = `${shortlistOwner}:${loadedProfileId}`;
  const shortlistCurrentKey = useRef(shortlistKey);
  useEffect(() => { shortlistCurrentKey.current = shortlistKey; }, [shortlistKey]);
  const [shortlistLoadedFor, setShortlistLoadedFor] = useState("");
  const shortlistCanAct = shortlistSessionReady && shortlistLoaded && shortlistLoadedFor === shortlistKey && Boolean(loadedProfileId);

  useEffect(() => {
    if (!shortlistSessionReady) return;
    let active = true;
    setSavedNow(false);
    setShortlistLoaded(false);
    setShortlistError(false);
    if (!loadedProfileId) return;
    if (!shortlistOwner || !shortlistAuthenticated) {
      setShortlistLoadedFor(shortlistKey);
      setShortlistLoaded(true);
      return;
    }
    void apiGet<{ saved?: { profile?: { tsap_id?: string } }[] }>(`/api/saved/${encodeURIComponent(shortlistOwner)}`)
      .then(({ ok, data }) => {
        if (!active) return;
        if (!ok || !Array.isArray(data?.saved)) { setShortlistError(true); return; }
        setSavedNow(data.saved.some(item => String(item.profile?.tsap_id || "").toUpperCase() === loadedProfileId));
        setShortlistLoadedFor(shortlistKey);
        setShortlistLoaded(true);
      }).catch(() => { if (active) setShortlistError(true); });
    return () => { active = false; };
  }, [shortlistOwner, shortlistAuthenticated, shortlistSessionReady, loadedProfileId, shortlistKey, shortlistAttempt]);
  const [needsLogin, setNeedsLogin] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const [reported, setReported] = useState(false);
  // A Block button that looks available on a return visit and then says "already
  // blocked" is a broken button, so the block list is read when the page loads.
  useEffect(() => {
    if (!shortlistSessionReady || !shortlistOwner || !shortlistAuthenticated || !loadedProfileId) return;
    let active = true;
    void apiGet<{ items?: { blocked?: string }[] }>(`/api/blocks/${encodeURIComponent(shortlistOwner)}`)
      .then(({ ok, data }) => {
        if (!active || !ok || !Array.isArray(data?.items)) return;
        setBlocked(data.items.some((b) => String(b?.blocked || "").toUpperCase() === loadedProfileId));
      }).catch(() => { /* the button stays available; the server is still the authority */ });
    return () => { active = false; };
  }, [shortlistSessionReady, shortlistOwner, shortlistAuthenticated, loadedProfileId]);
  const [unlocked, setUnlocked] = useState("");
  // 🔒 Contact QR dialog state — token-only, never the raw number.
  const [showContactQr, setShowContactQr] = useState(false);
  const [contactSvg, setContactSvg] = useState("");
  const [contactToken, setContactToken] = useState("");
  const [contactSecondsLeft, setContactSecondsLeft] = useState(0);
  const [contactBusy, setContactBusy] = useState(false);
  const [contactRedeeming, setContactRedeeming] = useState(false);
  const [contactUsed, setContactUsed] = useState(false);
  const [contactError, setContactError] = useState("");
  const [unlocking, setUnlocking] = useState(false);
  const [showUnlockModal, setShowUnlockModal] = useState(false);
  const [showProposalModal, setShowProposalModal] = useState(false);
  const [voiceUrl, setVoiceUrl] = useState("");
  const [interestNote, setInterestNote] = useState("");
  const [sentRequestId, setSentRequestId] = useState("");

  // A profile only has something to hear when its owner opted in: the public
  // payload carries voice_private, and /api/voice answers 404 uniformly when the
  // recording is private, missing, unapproved or the viewer is blocked. Asking
  // for every profile therefore bought a request that could not succeed and a
  // console error for a refusal the API makes on purpose. Ask only when the
  // owner has opted in, and swallow the refusal without logging it.
  // Ask unless the payload says the recording is private. The flag is a boolean
  // when present, but the serializer only sets it for the profile owner, so a
  // member viewing another member sees no flag at all - and treating that as
  // "private" would silently drop every voice note members are meant to hear.
  // An extra refused request is noise; a missing note is a broken feature.
  const voicePrivate = data?.profile?.voice_private ?? data?.voice_private;
  // A signed-out visitor gets the teaser, and member media is served to signed-in members
  // only: asking would buy a refused request for every anonymous page view. The teaser
  // carries the opt-in state instead (profile.has_voice), which the card renders.
  const voiceShared = voicePrivate !== true && !data?.signin_required;
  useEffect(() => {
    const id = loadedProfileId;
    if (!id) return;
    setVoiceUrl("");
    if (!voiceShared) return;
    let alive = true;
    fetch(`/api/voice/${encodeURIComponent(id)}`, { credentials: "same-origin", cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => { if (alive && j && j.has_voice) setVoiceUrl(String(j.voice_url || "")); })
      .catch(() => { /* expected refusal: no recording to play */ });
    return () => { alive = false; };
  }, [loadedProfileId, voiceShared]);

  const profile: Row = useMemo(() => data?.profile || {}, [data?.profile]);
  const rawChildren = String(profile.children ?? "").trim();
  const noChildrenValue = /^(none|0|no|no children|పిల్లలు లేరు)$/i.test(rawChildren);
  // Legacy records/drafts can contain a stale child count; never-married profiles never show it.
  const showChildrenDetail = !isNeverMarriedStatus(profile.marital_status);
  const profileText = useCallback((value: unknown, fallback = "—") => {
    const text = String(value ?? "").trim();
    if (!text) return fallback;
    return te ? text : apiDisplayMessage({ message_en: text }, false, fallback) || fallback;
  }, [te]);
  const displayChildren = noChildrenValue ? (te ? "లేరు" : "No children") : profileText(rawChildren);

  useEffect(() => {
    if (!data?.profile) return;
    const englishTerm = (value: unknown) => profileText(value, "");
    const name = String(profileName(profile) || profile.name || (te ? "సభ్యుల ప్రొఫైల్" : "Member profile")).trim();
    const facts = [
      profile.age ? `${profile.age} ${te ? "సంవత్సరాలు" : "years"}` : "",
      te ? profile.caste : englishTerm(profile.caste),
      te ? profile.education : englishTerm(profile.education),
      te ? profile.job : englishTerm(profile.job),
      te ? profile.district : englishTerm(profile.district),
    ].filter(Boolean);
    const brand = te ? "మన వివాహ (Mana Vivaha)" : "Mana Vivaha (మన వివాహ)";
    const title = `${name} (${loadedProfileId})${facts.length ? ` — ${facts.join(" • ")}` : ""} | ${brand}`;
    const description = te
      ? "సభ్యులు అందించిన వివాహ ప్రొఫైల్. వివరాలు స్వతంత్రంగా వెరిఫై కావు; ప్రొఫైల్ యజమాని అంగీకరించిన తర్వాతే ఖాతా పేజీల్లో సంప్రదింపు వివరాలు అందుబాటులో ఉంటాయి."
      : `${facts.length ? `${facts.join(" • ")}. ` : ""}Member-submitted profile. Details are not independently verified; contact details are available in account views only after profile-owner acceptance.`;
    document.title = title;
    const setMeta = (attribute: "name" | "property", key: string, content: string) => {
      let element = document.head.querySelector<HTMLMetaElement>(`meta[${attribute}="${key}"]`);
      if (!element) {
        element = document.createElement("meta");
        element.setAttribute(attribute, key);
        document.head.appendChild(element);
      }
      element.content = content;
    };
    setMeta("name", "description", description);
    setMeta("property", "og:title", title);
    setMeta("property", "og:description", description);
    setMeta("property", "og:locale", te ? "te_IN" : "en_IN");
    setMeta("name", "twitter:title", title);
    setMeta("name", "twitter:description", description);
  }, [data, profile, loadedProfileId, te, profileText]);

  const quality = (data?.quality as Row) || null;
  const importantNotes = te ? quality?.important_telugu : quality?.important_en;

  const load = useCallback(async (id: string) => {
    if (!id) return;
    const generation = ++profileGeneration.current;
    setLoading(true); setErr(""); setMsg(null);
    setUnlocked(""); setBlocked(false); setReported(false); setSentRequestId(""); setSafetyPrompt(""); setReportCategory(""); setReportDetail(""); setDuplicateRequest(false);
    setInterestNote(""); setNeedsLogin(false); setShowUnlockModal(false); setShowProposalModal(false);
    const { ok, status, data: d, errorTelugu } = await apiGet<Row>(`/api/search/${encodeURIComponent(id)}`);
    if (generation !== profileGeneration.current) return;
    setLoading(false);
    if (!ok || !d) {
      setData(null);
      setErr(status === 404
        ? (te ? `🔍 ఈ ప్రొఫైల్ ID దొరకలేదు: ${id} — ID సరిగా ఉందా చూసుకోండి. మీరు రిజిస్టర్ అయ్యారా?` : `🔍 Profile ID not found: ${id} — check the ID is correct (registered?)`)
        : (errorTelugu || (te ? "Profile లోడ్ కాలేదు — మళ్లీ ప్రయత్నించండి" : "Could not load this profile — please retry")));
      return;
    }
    setData(d);
  }, [te]);

  useEffect(() => {
    void load(idFromUrl);
  }, [idFromUrl, load]);

  useEffect(() => {
    if (!loadedProfileId || !shortlistSessionReady) return;
    void fetch("/api/view", {
      method: "POST", headers: authHeaders(),
      body: JSON.stringify({ tsap_id: loadedProfileId, viewer_id: myTsapId }),
    });
  }, [loadedProfileId, myTsapId, shortlistSessionReady]);

  const sendInterest = async (templateId?: string, noteOverride?: string) => {
    if (!shortlistSessionReady || loading || !loadedProfileId || interestBusy.current || sentRequestId || duplicateRequest) return;
    if (!myTsapId) { setNeedsLogin(true); return; }
    const generation = profileGeneration.current;
    interestBusy.current = true;
    setSending(true); setMsg(null);
    try {
    const noteToSend = (noteOverride ?? (interestNote || "")).trim();
    const { ok, data: d, status, errorTelugu: eTel, needsLogin: nl } = await apiPost<Row>("/api/interest/send",
      { from_id: myTsapId, to_id: loadedProfileId, channel: "search_page",
        ...(noteToSend ? { note: noteToSend } : {}),
        ...(templateId ? { template_id: templateId } : {}) });
    if (generation !== profileGeneration.current) return;
    if (nl) { setNeedsLogin(true); return; }
    if (ok && d?.success) {
      const rid = String((d as Row | null)?.request_id || "");
      if (rid) setSentRequestId(rid);
      setInterestNote("");
      setMsg({ ok: true, text: localizedApiMessage(d, "ఆసక్తి రిక్వెస్ట్ పంపించారు. Owner అంగీకారం తర్వాత ఖాతా పేజీలో సంప్రదింపు వివరాలు కనిపిస్తాయి; సందేశం చేరుతుందని హామీ లేదు.", "Interest sent. Contact details appear in account views after owner acceptance; notification delivery is not confirmed.") });
        }
    else if (status === 402) setMsg({ ok: false, text: te ? "క్రెడిట్లు అయిపోయాయి. ప్లాన్లు, ధరలు ధరల పేజీలో ఉన్నాయి; చెల్లింపు ఇంకా తెరవలేదు. సంప్రదింపు వివరాలు అవతలి వారు అంగీకరించిన తర్వాతే చూపిస్తాం." : "Credits are depleted. Plans and prices are on the pricing page; paid checkout has not opened yet. Contact sharing follows acceptance." });
    else if (status === 404) setMsg({ ok: false, text: te ? "మీ Profile ID register చెయ్యలేదు — ముందు FREE register చెయ్యండి." : "Your Profile ID is not registered — FREE register first." });
    else setMsg({ ok: false, text: status === 0
      ? (te ? "ఆసక్తి రిక్వెస్ట్ నమోదైందో నిర్ధారించలేకపోయాం. మళ్లీ పంపే ముందు Requests చూడండి." : "Could not confirm the interest. Check Requests before sending again.")
      : eTel || (te ? "ఆసక్తి రిక్వెస్ట్ పంపలేకపోయాం." : "Could not send the interest.") });
    } finally { interestBusy.current = false; setSending(false); }
  };

  const doUnlock = async () => {
    if (!shortlistSessionReady || loading || !loadedProfileId || unlocking) return;
    if (!myTsapId) {
      setShowUnlockModal(true);
      return;
    }
    const generation = profileGeneration.current;
    setUnlocking(true); setMsg(null);
    const { ok, data: d, needsLogin: nl, errorTelugu: eTel } = await apiPost<Row>("/api/unlock",
      { viewer_id: myTsapId, target_id: loadedProfileId });
    setUnlocking(false);
    if (generation !== profileGeneration.current) return;
    if (nl) {
      setShowUnlockModal(true);
      return;
    }
    if (ok && d?.success) {
      setUnlocked("yes");   // access flag only — the number never reaches this page
      setMsg({ ok: true, text: localizedApiMessage(d, "✅ అంగీకారం తర్వాత సంప్రదింపు వివరాలు అందుబాటులో ఉన్నాయి.", "✅ Contact details are available after acceptance.") });
    } else {
      setShowUnlockModal(true);
      setMsg({ ok: false, text: eTel || localizedApiMessage(d, "Contact access అందుబాటులో లేదు.", "Contact access is not available.") });
    }
  };

  const toggleSave = async () => {
    if (!shortlistCanAct || shortlistSaving) return;
    if (!shortlistOwner || !shortlistAuthenticated) { setNeedsLogin(true); return; }
    const actionKey = shortlistKey;
    setShortlistSaving(true);
    try {
      const { ok, data: d, status, needsLogin: nl, errorTelugu: eTel } = await apiPost<Row>("/api/save", { tsap_id: shortlistOwner, target_id: loadedProfileId, saved: !savedNow });
      if (shortlistCurrentKey.current !== actionKey) return;
      if (status === 0) { setMsg({ ok: false, text: te ? "షార్ట్‌లిస్ట్ మారిందో నిర్ధారించలేకపోయాం. ఇదే చర్యను మళ్లీ ప్రయత్నించడం సురక్షితం." : "Could not confirm the shortlist update. Retrying the same action is safe." }); return; }
      if (nl) { setNeedsLogin(true); return; }
      if (!ok || !d?.success || typeof d.saved !== "boolean") { setMsg({ ok: false, text: eTel || (te ? "షార్ట్‌లిస్ట్ నవీకరించలేకపోయాం." : "Could not update your shortlist.") }); return; }
      setSavedNow(d.saved);
      setMsg({ ok: true, text: localizedApiMessage(d, "షార్ట్‌లిస్ట్ నవీకరించబడింది.", "Shortlist updated.") });
    } finally {
      setShortlistSaving(false);
    }
  };

  const safetyAction = async (action: "block" | "report") => {
    if (!shortlistSessionReady || loading || !loadedProfileId || safetyBusy.current) return;
    if (!myTsapId) { setNeedsLogin(true); return; }
    if (action === "report" && !reportCategory) return;
    const generation = profileGeneration.current;
    safetyBusy.current = true; setSafetyPending(true); setMsg(null);
    try {
      const payload = action === "block"
        ? { tsap_id: myTsapId, block_id: loadedProfileId, reason: "profile page నుంచి" }
        : { reporter_id: myTsapId, target_id: loadedProfileId, category: reportCategory, detail: reportDetail.trim().slice(0, 300) };
      const { ok, data: d, needsLogin: nl, errorTelugu: eTel } = await apiPost<Row>(`/api/${action}`, payload);
      if (generation !== profileGeneration.current) return;
      if (nl) { setNeedsLogin(true); return; }
      if (ok && d?.success) {
        if (action === "block") { setBlocked(true); setUnlocked(""); }
        else setReported(true);
        setSafetyPrompt("");
        setMsg({ ok: true, text: action === "block"
          ? localizedApiMessage(d, "ప్రొఫైల్ బ్లాక్ చేయబడింది.", "Profile blocked.")
          : localizedApiMessage(d, "ఫిర్యాదు సమర్పించబడింది. రివ్యూకు పట్టే సమయం మారవచ్చు.", "Report submitted. Review timing may vary.") });
      } else setMsg({ ok: false, text: eTel || (te ? "చర్యను నిర్ధారించలేకపోయాం. మళ్లీ చూడండి." : "Could not confirm the action. Please check again.") });
    } finally { safetyBusy.current = false; setSafetyPending(false); }
  };

  const shareWhatsApp = () => {
    if (!profile?.tsap_id) return;
    const details = [
      profile.age != null && String(profile.age).trim() ? `${profile.age}y` : "",
      profileText(profile.height, ""),
      profileText(profile.caste, ""),
      profileText(profile.education, ""),
      profileText(profile.job, ""),
      profileText(profile.district, ""),
      profile.state ? stateFullName(profile.state, te) : "",
      profileText(profile.salary, ""),
    ].filter((value) => String(value || "").trim());
    // A nameless profile is identified by its Profile ID, so the ID is not repeated in
    // brackets beside itself: the bracket is there to disambiguate a name.
    const shareName = firstName(profileIdentifiedBy(profile));
    const shareId = String(profile.tsap_id || "").trim();
    const shareWho = shareId && shareName !== shareId ? `${shareName} (${shareId})` : shareName;
    const text = [
      te
        ? `🙏 మన వివాహ (Mana Vivaha) ప్రొఫైల్ — ${shareWho}`
        : `🙏 Mana Vivaha profile — ${shareWho}`,
      details.length ? details.join(" • ") : "",
      te
        ? "🔒 ప్రొఫైల్ యజమాని అంగీకరించాకే సంప్రదింపు వివరాలు కనిపిస్తాయి. ప్రొఫైల్ వివరాలను స్వతంత్రంగా నిర్ధారించండి."
        : "🔒 Contact details are shared only after the profile owner accepts. Verify profile information independently.",
      `${te ? "పూర్తి వివరాలు" : "Full details"}: ${SITE_CONFIG.siteUrl.replace(/\/+$/, "")}/search/${encodeURIComponent(String(profile.tsap_id))}`,
    ].filter(Boolean).join("\n");
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener,noreferrer");
  };

  const printBiodata = () => {
    if (!profile) return;
    const printWindow = window.open("", "_blank");
    if (!printWindow) { window.print(); return; }
    // 🛡️ P0 FIX: escape every user-submitted field before string-interpolating
    // it into raw HTML (see escapeHtml() doc comment above for why this matters).
    const e = escapeHtml;
    const field = (value: unknown, fallback = "—") => e(profileText(value, fallback));
    const nameOrId = e(profileName(profile) || profile.tsap_id);
    const tsapId = e(profile.tsap_id);
    const copy = te ? {
      pageTitle: "వివాహ బయోడేటా",
      title: "వివాహ పరిచయ పత్రం",
      subtitle: "తెలుగు మ్యాట్రిమోనీ · తెలంగాణ మరియు ఆంధ్రప్రదేశ్",
      name: "పేరు",
      ageHeight: "వయస్సు / ఎత్తు",
      community: "కులం / ఉపకులం",
      gothram: "గోత్రం",
      starSign: "నక్షత్రం / రాశి",
      education: "విద్య",
      occupation: "ఉద్యోగం / వృత్తి",
      salary: "వార్షిక ఆదాయం",
      location: "ప్రాంతం",
      maritalStatus: "వైవాహిక స్టేటస్",
      family: "కుటుంబ నేపథ్యం",
      dosham: "కుజ దోషం",
      diet: "ఆహారపు అలవాటు",
      listedBy: "ప్రొఫైల్ చేర్చినది (స్వయం ప్రకటిత)",
      about: "సభ్యుడు అందించిన పరిచయం:",
      footer: "సభ్యులు అందించిన వివరాలు. స్వతంత్రంగా నిర్ధారించండి.",
      years: "సం.",
    } : {
      pageTitle: "Marriage Biodata",
      title: "Marriage Profile",
      subtitle: "Telugu Matrimony · Telangana & Andhra Pradesh",
      name: "Name",
      ageHeight: "Age / height",
      community: "Community / sub-community",
      gothram: "Gothram",
      starSign: "Nakshatra / moon sign",
      education: "Education",
      occupation: "Occupation / work",
      salary: "Annual income",
      location: "Location",
      maritalStatus: "Marital status",
      family: "Family background",
      dosham: "Manglik status",
      diet: "Diet",
      listedBy: "Listed by (self-reported)",
      about: "Member-provided introduction:",
      footer: "Member-submitted details; verify independently.",
      years: "years",
    };
    const brand = te ? "మన వివాహ (Mana Vivaha)" : "Mana Vivaha (మన వివాహ)";
    const locationValue = [profileText(profile.district, ""), profile.state ? stateFullName(profile.state, te) : ""]
      .filter(Boolean).join(", ") || "—";
    const ageValue = profile.age != null && String(profile.age).trim()
      ? `${e(profile.age)} ${copy.years}`
      : "—";
    const html = `<!DOCTYPE html>
<html lang="${te ? "te-IN" : "en-IN"}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${e(copy.pageTitle)} — ${nameOrId}</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #fff; color: #1e293b; padding: 24px; }
    .card { max-width: 650px; margin: 0 auto; border: 4px double #7A0C2E; border-radius: 16px; padding: 24px; background: #fffdfa; }
    .header { text-align: center; border-bottom: 2px solid #D4AF37; padding-bottom: 16px; margin-bottom: 20px; }
    .title { color: #7A0C2E; font-size: 24px; font-weight: bold; margin: 0; }
    .sub { color: #8B6914; font-size: 13px; margin-top: 4px; font-weight: 600; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 16px; }
    .item { background: #fff; padding: 10px 14px; border: 1px solid #fed7aa; border-radius: 8px; }
    .label { font-size: 11px; color: #64748b; font-weight: bold; }
    .val { font-size: 14px; color: #0f172a; font-weight: bold; margin-top: 2px; overflow-wrap: anywhere; }
    .about { margin-top: 16px; padding: 12px; background: #fff; border: 1px solid #fed7aa; border-radius: 8px; font-size: 13px; line-height: 1.5; }
    .footer { text-align: center; margin-top: 24px; font-size: 11px; color: #64748b; border-top: 1px solid #e2e8f0; padding-top: 12px; }
    @media print { body { padding: 0; } .card { max-width: none; border-radius: 0; } }
  </style>
</head>
<body>
  <div class="card">
    <div class="header">
      <div class="title">${brand} — ${e(copy.title)}</div>
      <div class="sub">${e(copy.subtitle)} · ID: ${tsapId}</div>
    </div>
    <div class="grid">
      <div class="item"><div class="label">${e(copy.name)}</div><div class="val">${nameOrId}</div></div>
      <div class="item"><div class="label">${e(copy.ageHeight)}</div><div class="val">${ageValue} · ${field(profile.height)}</div></div>
      <div class="item"><div class="label">${e(copy.community)}</div><div class="val">${field(profile.caste)} ${(() => { const sub = subcommunityLabel(profile.caste, profile.sub_caste, { telugu: te, allowComposed: false }); return sub ? `(${field(sub, "")})` : ""; })()}</div></div>
      <div class="item"><div class="label">${e(copy.gothram)}</div><div class="val">${field(profile.gothram)}</div></div>
      <div class="item"><div class="label">${e(copy.starSign)}</div><div class="val">${field(profile.star)} / ${field(profile.rasi)}</div></div>
      <div class="item"><div class="label">${e(copy.education)}</div><div class="val">${field(profile.education)} ${field(profile.education_detail, "")}</div></div>
      <div class="item"><div class="label">${e(copy.occupation)}</div><div class="val">${field(profile.job)} ${profileText(profile.company, "") ? `@ ${field(profile.company, "")}` : ""}</div></div>
      <div class="item"><div class="label">${e(copy.salary)}</div><div class="val">${field(profile.salary)}</div></div>
      <div class="item"><div class="label">${e(copy.location)}</div><div class="val">${e(locationValue)}</div></div>
      <div class="item"><div class="label">${e(copy.maritalStatus)}</div><div class="val">${field(profile.marital_status)}</div></div>
      <div class="item"><div class="label">${e(copy.family)}</div><div class="val">${field(profile.family_type)} · ${field(profile.family_status)}</div></div>
      ${profileText(profile.diet, "") ? `<div class="item"><div class="label">${e(copy.diet)}</div><div class="val">${e(dietLabel(profile.diet, te))}</div></div>` : ""}
      ${profileText(profile.profile_for, "") ? `<div class="item"><div class="label">${e(copy.listedBy)}</div><div class="val">${e(profileForLabel(profile.profile_for, te))}</div></div>` : ""}
    </div>
    ${profile.about_myself ? `<div class="about"><b>${e(copy.about)}</b> ${field(profile.about_myself, te ? "" : "English version not available.")}</div>` : ""}
    <div class="footer">
      ${e(copy.footer)} · ${e(SITE_CONFIG.domain)}/search/${tsapId}
    </div>
  </div>
  <script>window.onload = function() { window.print(); };</script>
</body>
</html>`;
    printWindow.document.write(html);
    printWindow.document.close();
  };

  // 🔒 The backend no longer returns the raw number here: `unlocked` is only
  // an access flag. Contact happens through a short-lived single-use QR token
  // (dialog below) so the digits never render on this page.
  const openContactQr = async () => {
    if (!myTsapId || !loadedProfileId || contactBusy) return;
    setContactBusy(true); setContactError(""); setContactUsed(false);
    const { ok, data, errorTelugu } = await apiPost<{ ok?: boolean; token?: string; expires_in?: number }>(
      "/api/contact/token", { viewer_id: myTsapId, target_id: loadedProfileId });
    if (!ok || !data?.token) {
      setContactBusy(false);
      setContactError(errorTelugu || (te ? "QR ఇప్పుడు ఇవ్వలేకపోయాం — కొద్దిసేపటి తర్వాత ప్రయత్నించండి." : "Could not create the QR now — please try again shortly."));
      return;
    }
    const token = String(data.token);
    const url = `${window.location.origin}/contact/resolve#t=${encodeURIComponent(token)}`;
    try {
      const svg = await contactQrSvg(url);
      setContactToken(token);
      setContactSecondsLeft(Math.max(1, Number(data.expires_in) || 300));
      setContactSvg(svg);
      setShowContactQr(true);
    } catch {
      setContactError(te ? "QR రెండర్ చేయలేకపోయాం — మళ్లీ ప్రయత్నించండి." : "Could not render the QR — please try again.");
    }
    setContactBusy(false);
  };

  const redeemContactQr = async () => {
    if (!contactToken || contactRedeeming) return;
    setContactRedeeming(true);
    const { ok, data, errorTelugu } = await apiPost<{ ok?: boolean; wa_link?: string }>(
      "/api/contact/resolve", { token: contactToken });
    setContactRedeeming(false);
    if (ok && data?.ok && data.wa_link) {
      setContactUsed(true);
      window.open(String(data.wa_link), "_blank", "noopener,noreferrer");
    } else {
      setContactUsed(true);
      setContactError(errorTelugu || (te ? "ఈ QR ఇక చెల్లదు — కొత్త QR తీయండి." : "This QR is no longer valid — create a fresh one."));
    }
  };

  // Arrive from /requests "View contact QR": open the QR directly. This only
  // calls /api/contact/token (403 not_mutual just shows the error); it never
  // calls /api/unlock.
  const autoQrTried = useRef(false);
  useEffect(() => {
    if (autoQrTried.current || !myTsapId || !loadedProfileId) return;
    if (new URLSearchParams(window.location.search).get("contact") !== "qr") return;
    autoQrTried.current = true;
    void openContactQr();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [myTsapId, loadedProfileId]);

  useEffect(() => {
    if (!showContactQr) return;
    const timer = window.setInterval(() => setContactSecondsLeft(s => Math.max(0, s - 1)), 1000);
    return () => window.clearInterval(timer);
  }, [showContactQr]);

  // The band carries the member's own photo when the profile allows it. A protected
  // photo is never rendered here at all: the same permission state that keeps it out of
  // the photo card below keeps it out of the band.
  const bandPhoto = data && data.is_photo_blur !== true && profile.photo_url
    ? { src: String(profile.photo_url), alt: "" }
    : null;
  const photoPrivate = Boolean(data && data.is_photo_blur === true);
  // The hero carries identity only: the two or three facts a stranger actually
  // decides on. Verification, status and completeness nudges live in the details
  // card below, where a nudge belongs and where it cannot outshout the name.
  const heroFacts = [
    profile.age != null && String(profile.age).trim() ? `${profile.age} ${te ? "సం." : "yrs"}` : "",
    profileText(profile.height, ""),
    profileText(profile.caste, ""),
  ].filter(Boolean);

  // Signed-out visitors get a teaser from the API: the CTA is driven by the
  // signin_required flag in the payload, never by guessing at empty fields.
  if (data?.signin_required) {
    const t = (data.profile || {}) as Row;
    const teaserRows: Array<[string, string]> = [
      [te ? "ఎవరి కోసం" : "Profile for", String(t.profile_for || t.gender || "—")],
      [te ? "వయస్సు" : "Age", t.age ? String(t.age) : "—"],
      [te ? "వైవాహిక స్టేటస్" : "Marital status", String(t.marital_status || "—")],
      [te ? "జిల్లా" : "District", String(t.district || "—")],
      [te ? "రాష్ట్రం" : "State", String(t.state || "—")],
      [te ? "ఫోటో" : "Photo", t.has_photo ? "Available" : "Not added"],
    ];
    return (
      <div className="mv-profile-workspace mx-auto max-w-3xl px-4 py-6">
        <div className="profile-lookup flex items-center gap-2">
          <Link href="/matches" className="inline-flex min-h-11 items-center text-[12px] font-bold text-[#7A0C2E]">← Matches</Link>
        </div>
        <section className="relative mt-4 overflow-hidden rounded-3xl border border-[#D4AF37]/40 shadow-xl">
          <div aria-hidden="true" className="absolute inset-0 bg-[linear-gradient(160deg,#2B0410_0%,#7A0C2E_52%,#3A0616_100%)]" />
          <div aria-hidden="true" className="absolute -right-20 -top-24 h-64 w-64 rounded-full bg-[#D4AF37]/20 blur-3xl" />
          <div className="relative p-5 sm:p-8">
            <div className="flex items-center gap-3">
              <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-white/10 ring-1 ring-white/25">
                <Lock aria-hidden="true" className="h-5 w-5 text-[#F4D58D]" />
              </span>
              <p className="text-[11px] font-black uppercase tracking-[0.18em] text-[#F4D58D]">
                {te ? "లాగిన్ అవసరం" : "Sign-in required"}
              </p>
            </div>
            <h1 className="mt-4 text-[26px] font-black leading-tight text-white sm:text-3xl">
              {te ? "పూర్తి ప్రొఫైల్ సభ్యులకే" : "Full profiles are for signed-in members"}
            </h1>
            <p className="mt-2 max-w-xl text-[13px] leading-relaxed text-white/75 sm:text-sm">
              {te
                ? "పేరు, కులం, విద్య, ఉద్యోగం, కుటుంబ వివరాలు సభ్యులకే కనిపిస్తాయి. నమోదు ఉచితం — మొదటి 3 రిక్వెస్ట్‌లు ఉచితం."
                : "Name, caste, education, occupation and family details are shown to signed-in members. Registration is free, including your first three interest requests."}
            </p>
            <ul className="mt-5 flex flex-wrap gap-2">
              {teaserRows.map(([label, value]) => (
                <li key={label} className="rounded-full bg-[#5E1329] px-3 py-1.5 text-[12px] font-bold text-white ring-1 ring-white/25 sm:text-[11px]">
                  <span className="font-black text-[#F0D9A6]">{label}</span>
                  <span className="ml-1.5 font-black">{value}</span>
                </li>
              ))}
            </ul>
            <div className="mt-6 flex flex-col gap-2 sm:flex-row">
              <Link href="/login" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-[#F4D58D] px-5 py-3 text-sm font-black text-[#3A0616] shadow-lg transition hover:brightness-105">
                <LogIn aria-hidden="true" className="h-4 w-4" />
                {te ? "లాగిన్" : "Sign in"}
              </Link>
              <Link href="/register" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-white/40 px-5 py-3 text-sm font-bold text-white transition hover:bg-white/10">
                <UserRound aria-hidden="true" className="h-4 w-4" />
                {te ? "ఉచిత రిజిస్ట్రేషన్" : "Register free"}
              </Link>
            </div>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="mv-profile-workspace mx-auto max-w-5xl px-4 py-6">
      <Tilt3D />
      <div className="profile-lookup flex items-center gap-2">
        <Link href="/matches" className="inline-flex min-h-11 items-center text-[12px] font-bold text-[#7A0C2E]">← Matches</Link>
        <div className="flex flex-1 items-center gap-2 rounded-2xl border border-rose-200 bg-white px-3 py-2">
          <span>🔍</span>
          <input value={searchId} onChange={(e) => setSearchId(e.target.value.toUpperCase())}
            onKeyDown={(e) => { if (e.key === "Enter") void load(searchId.trim()); }}
            placeholder={te ? "Profile ID" : "Search by Profile ID"} aria-label={te ? "Profile ID వెతకండి" : "Profile ID search"}
            className="flex-1 bg-transparent text-sm outline-none" />
          <button type="button" onClick={() => void load(searchId.trim())} className="rounded-xl bg-[#7A0C2E] px-3 py-1.5 text-[12px] font-bold text-white min-h-11">{te ? "చూడు" : "View"}</button>
        </div>
      </div>

      {loading ? <ProfileSkeleton /> : null}
      {!loading && err ? (
        <div className="mv-note mt-6 text-center">
          <h1 className="profile-error-heading font-bold text-amber-900">{err}</h1>
          <div className="mt-3 flex flex-wrap justify-center gap-2">
            <Link href="/matches" className="mv-btn mv-btn--primary min-h-11">{te ? "💞 Matches చూడు" : "💞 See matches"}</Link>
            <Link href="/register" className="rounded-xl border border-[#7A0C2E] px-4 py-2 text-sm font-bold text-[#7A0C2E]">🆓 Register FREE</Link>
          </div>
        </div>
      ) : null}

      {needsLogin ? <div className="mt-4"><AuthGate note={te ? "ఆసక్తి రిక్వెస్ట్ పంపడం, షార్ట్‌లిస్ట్, బ్లాక్ చేయడం — వీటికి లాగిన్ కావాలి (మీ గోప్యత కోసం)." : "Interest, shortlist, block — these actions need login (for your privacy)."} /></div> : null}

      {!loading && !err && data ? (
        <>
          <SceneStage
            className="mv-stage--profile"
            eyebrow={myTsapId && profile.tsap_id === myTsapId ? `${te ? "ప్రొఫైల్" : "PROFILE"} · ${profile.tsap_id || ""}` : te ? "ప్రొఫైల్" : "PROFILE"}
            title={<span className={te ? "telugu" : ""}>{myTsapId && profile.tsap_id === myTsapId ? (profileDisplayName(profile) || (te ? "ప్రొఫైల్" : "Profile")) : firstName(profileIdentifiedBy(profile))}</span>}
            facts={heroFacts.length ? <>{heroFacts.map((fact) => <li key={fact}>{fact}</li>)}</> : null}
            actions={
              <button type="button" onClick={() => void sendInterest()} disabled={sending || Boolean(sentRequestId) || duplicateRequest || !shortlistSessionReady || loading}
                className="mv-btn mv-btn--gold min-h-12 px-5 py-2.5 text-sm font-extrabold disabled:opacity-60">
                {sending ? (te ? "పంపిస్తున్నాం…" : "Sending…") : (sentRequestId || duplicateRequest) ? (te ? "ఆసక్తి రిక్వెస్ట్ పంపాం" : "Interest sent") : (
                  /* The free-request count used to sit inside the label, which pushed the
                     Telugu verb down to a size where పం and సం read alike on a phone. The
                     label now carries the action alone at full size and the count is a
                     badge beside it, so the word the button is for is the biggest thing
                     on it. The wording itself is unchanged; the copy pass owns that. */
                  <span className="inline-flex items-center gap-2">
                    <span style={{fontSize: "17px", lineHeight: 1}} className="font-extrabold">{te ? "ఆసక్తి రిక్వెస్ట్ పంపండి" : "Send interest"}</span>
                    {/* The badge is decoration; the count is announced by the visually hidden
                       sibling after it, so the accessible name reads "Send interest (FREE 3)"
                       as real text rather than a label on a generic span. */}
                    <span aria-hidden="true" style={{fontSize: "10.5px", lineHeight: 1.4}} className="rounded-full bg-black/12 px-2 py-0.5 font-black uppercase tracking-wider">{te ? "FREE 3" : "FREE 3"}</span>
                    <span className="sr-only">{te ? "(FREE 3)" : "(FREE 3)"}</span>
                  </span>
                )}
              </button>
            }
            photo={bandPhoto}
          />
          <section className="profile-details mv-surface mv-surface__body mv-card mt-4">

            {myTsapId && profile.tsap_id === myTsapId ? (
              <div className="mt-3 flex items-center justify-between bg-amber-50 border border-amber-300 rounded-2xl p-3">
                <div className="text-xs font-bold text-maroon flex items-center gap-1.5">
                  <StatusText text="👑" />
                  <span>{te ? "ఇది మీ స్వంత ప్రొఫైల్ (మీరు ఎప్పుడైనా వివరాలు మార్చుకోవచ్చు)" : "This is your profile (You can edit anytime)"}</span>
                </div>
                <Link
                  href="/me"
                  className="px-3.5 py-1.5 rounded-xl maroon-gradient text-white text-xs font-bold shadow-xs hover:brightness-105 transition flex items-center gap-1"
                >
                  <StatusText text="✏️" />
                  <span>{te ? "వివరాలు ఎడిట్ చేయండి" : "Edit Profile"}</span>
                </Link>
              </div>
            ) : null}

            {voiceUrl ? (
              <div className="mt-3">
                <VoiceBiodataPlayer voiceUrl={voiceUrl} name={profile.full_name} role={profile.gender} />
              </div>
            ) : null}

            <p className="profile-boundary">{te ? "సభ్యులు అందించిన వివరాలు. Badge లేదా profile completion మొత్తం వివరాలకు వెరిఫికేషన్ కాదు. స్వతంత్రంగా నిర్ధారించండి." : "Member-submitted details. Badges and profile completion do not verify every claim. Check details independently."}</p>


            {/* Status, verification and completeness: kept off the hero so the first
                screen is identity, and kept here so nothing is lost. The unverified
                phone state is amber rather than cool blue, to stay on palette. */}
            <div className="mt-3">
              <div className="flex flex-wrap gap-2 text-[11px]">
                  {profile.phone_verified
                    ? <span className="rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-800" title={te ? "OTP ఈ phone number వినియోగాన్ని మాత్రమే నిర్ధారిస్తుంది; గుర్తింపు లేదా profile వివరాలను కాదు." : "OTP confirms access to this phone number only, not identity or other profile details."}>{te ? "ఫోన్ OTP నమోదు" : "Phone OTP recorded"}</span>
                    : <span className="rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 font-semibold text-amber-900" title={te ? "ఈ phone number కు OTP check నమోదు కాలేదు" : "No phone OTP check is recorded for this number"}>{te ? "ఫోన్ OTP నమోదు కాలేదు" : "Phone OTP not recorded"}</span>}
                  {profile.id_verified ? <span className="rounded-full border border-blue-300 bg-blue-50 px-2 py-0.5 font-extrabold text-blue-800" title={te ? "ప్రభుత్వ ID ను staff manual గా పరిశీలించారు; ఇది ఇతర వివరాలను వెరిఫై చేయదు" : "Government ID manually reviewed by staff; this does not verify other profile details"}><IdCard aria-hidden="true" className="mr-1 inline h-3 w-3" />{te ? "ప్రభుత్వ ID రివ్యూ" : "Government ID reviewed"}</span> : null}
                  {profile.selfie_verified ? <span className="rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-800" title={te ? "సెల్ఫీ చిత్రం staff రివ్యూలో ఆమోదించబడింది; ఇది liveness check కాదు" : "Selfie image approved in staff review; this is not a liveness check"}><ScanFace aria-hidden="true" className="mr-1 inline h-3 w-3" />{te ? "సెల్ఫీ రివ్యూ" : "Selfie reviewed"}</span> : null}
                  {profile.boosted ? <span className="rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 font-semibold text-amber-800"><Zap aria-hidden="true" className="mr-1 inline h-3 w-3" />{te ? "బూస్ట్ చేయబడింది" : "Boosted"}</span> : null}
                  {isExplicitTrue(profile.is_nri) ? <span className="rounded-full border border-sky-300 bg-sky-50 px-2 py-0.5 font-semibold text-sky-800"><Plane aria-hidden="true" className="mr-1 inline h-3 w-3" />NRI{profile.country && profileText(profile.country, "") !== "India" ? ` • ${profileText(profile.country, "")}` : ""}</span> : null}
                  {profile.profession_label && profileText(profile.profession_label, "") ? <span className="rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 font-semibold text-amber-800">{profileText(profile.profession_label, "")}</span> : null}
              </div>
                <span className="rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 font-semibold text-amber-900">{quality?.percent ?? 0}% {te ? "ప్రొఫైల్ పూర్తి" : "Profile complete"}</span>
                {photoPrivate ? <span className="rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 font-semibold text-amber-900"><LockKeyhole aria-hidden="true" className="h-3.5 w-3.5" />{te ? "ఫోటో గోప్యతలో ఉంది" : "Photo kept private"}</span> : null}
            </div>
            <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 text-[13px] text-slate-700 sm:grid-cols-3">
              {([
                [te ? "వయస్సు" : "Age", profile.age != null && String(profile.age).trim() ? `${profile.age} ${te ? "సం." : "years"}` : "—", CalendarDays],
                [te ? "ఎత్తు" : "Height", profileText(profile.height), Ruler],
                [te ? "కులం / ఉపకులం" : "Community / sub-community", `${profileText(profile.caste)}${(() => { const sub = subcommunityLabel(profile.caste, profile.sub_caste, { telugu: te }); return sub ? ` (${sub})` : ""; })()}`, Landmark],
                [te ? "చదువు" : "Education", `${profileText(profile.education)}${profileText(profile.education_detail, "") ? ` ${profileText(profile.education_detail, "")}` : ""}`, GraduationCap],
                [te ? "ఉద్యోగం" : "Occupation", `${profileText(profile.job)}${profileText(profile.company, "") ? ` @ ${profileText(profile.company, "")}` : ""}`, BriefcaseBusiness],
                [te ? "ఆదాయం" : "Income", profileText(profile.salary), Wallet],
                [te ? "ప్రాంతం" : "Location", `${profileText(profile.district)}, ${profile.state ? stateFullName(profile.state, te) : "—"}`, MapPin],
                [te ? "నక్షత్రం / రాశి (సూచన)" : "Nakshatra / moon sign (reference)", `${profileText(profile.star)} / ${profileText(profile.rasi)}`, Star],
                [te ? "వైవాహిక స్టేటస్" : "Marital status", profileText(profile.marital_status), Heart],
                ...(showChildrenDetail ? [[te ? "పిల్లలు" : "Children", displayChildren, Baby]] : []),
                ...(profileText(profile.diet, "") ? [[te ? "ఆహారపు అలవాటు" : "Diet", dietLabel(profile.diet, te), Salad]] : []),
                ...(profileText(profile.profile_for, "") ? [[te ? "ప్రొఫైల్ చేర్చినది (స్వయం ప్రకటిత)" : "Listed by (self-reported)", profileForLabel(profile.profile_for, te), UserRound]] : []),
                [te ? "గోత్రం (సూచన)" : "Gothram (reference)", profileText(profile.gothram), Landmark],
                [te ? "కుటుంబం" : "Family", `${profileText(profile.family_type)} · ${profileText(profile.family_status)}`, UsersRound],
                // Dosham is not rendered: the profile JSON does not carry it, so the row was
                // always blank for every other member. The value is still stored and still
                // used for matching filters; showing it is a product decision, and until that
                // is made the UI must not imply a field the API withholds.
              ] as [string, string, LucideIcon][]).map(([k, v, Icon]) => (
                <div key={String(k)}>
                  <dt className="text-[11px] text-slate-500"><span className="mr-1 inline-block align-middle"><Icon aria-hidden="true" className="h-3.5 w-3.5" /></span>{String(k)}</dt>
                  <dd className="font-semibold">{String(v)}</dd>
                </div>
              ))}
            </dl>

            {profile.about_myself ? (
              <div className="mt-4 rounded-2xl bg-slate-50 p-3">
                <p className="text-[12px] font-bold text-slate-700">{te ? "📝 మీ గురించి" : "📝 About"}</p>
                <p className="mt-1 text-[13px] text-slate-700">{te ? profile.about_myself : apiDisplayMessage(profile.about_myself, false, "This member-provided description is available only in the language submitted.")}</p>
              </div>
            ) : null}

            {(Array.isArray(data.observations) && data.observations.length > 0)
              || (Array.isArray(data.differences) && data.differences.length > 0)
              || (Array.isArray(data.preference_checks) && data.preference_checks.length > 0) ? (
              <section className="mv-rowblock mt-4 !p-4" aria-labelledby="profile-facts-title">
                <h2 id="profile-facts-title" className="text-sm font-extrabold text-slate-800">
                  {te ? "ప్రొఫైల్ వివరాలు పరిశీలించండి" : "Profile details to review"}
                </h2>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-600">
                  {te ? "ఇవి సభ్యులు ఇచ్చిన వివరాల మధ్య ఉన్న పోలికలు మాత్రమే; compatibility లేదా గుర్తింపు verdict కాదు." : "These are comparisons of member-entered details only—not a compatibility or identity verdict."}
                </p>
                {Array.isArray(data.observations) && data.observations.length > 0 && (
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-[12px] text-slate-700">
                    {data.observations.slice(0, 4).map((item: string, i: number) => <li key={`observation-${i}`}>{te ? ((Array.isArray(data.observations_te) && data.observations_te[i]) || item) : apiDisplayMessage(item, false, "This detail is not available in English.")}</li>)}
                  </ul>
                )}
                {Array.isArray(data.differences) && data.differences.length > 0 && (
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-[12px] text-slate-700">
                    {data.differences.slice(0, 4).map((item: string, i: number) => <li key={`difference-${i}`}>{te ? ((Array.isArray(data.differences_te) && data.differences_te[i]) || item) : apiDisplayMessage(item, false, "This detail is not available in English.")}</li>)}
                  </ul>
                )}
                {Array.isArray(data.preference_checks) && data.preference_checks.length > 0 && (
                  <div className="mt-3 space-y-1 border-t border-slate-200 pt-2">
                    <p className="text-[11px] font-bold text-slate-700">{te ? "మీరు నమోదు చేసిన preferences" : "Your explicitly saved preferences"}</p>
                    {data.preference_checks.slice(0, 4).map((item: Row, i: number) => (
                      <p key={`preference-${i}`} className="text-[11px] text-slate-600">{te ? (item.note_te || item.note || item.label || item.status) : apiDisplayMessage({ message_en: item.note_en || item.label_en || item.status_en, message: item.note || item.label || item.status }, false, "Your saved preference details are not available in English.")}</p>
                    ))}
                  </div>
                )}
              </section>
            ) : null}
          </section>

          <PrivatePhotoAccessCard key={`${myTsapId}:${loadedProfileId}`} profile={profile} myTsapId={myTsapId} isPrivatePhoto={data.is_photo_blur === true} />

          {myTsapId && loadedProfileId && myTsapId !== loadedProfileId ? (
            <RequestCoach key={`${myTsapId}:${loadedProfileId}`} fromId={myTsapId} toId={loadedProfileId} refreshKey={sentRequestId} onDuplicate={setDuplicateRequest} onPickNote={(text) => setInterestNote(text)} />
          ) : null}
          {/* 🔒 Contact access is gated by profile-owner acceptance */}
          <section className="profile-contact mv-surface mv-surface__body mv-card mt-4 border-rose-200">
            <h2 className="text-lg font-extrabold text-[#7A0C2E]">
              <LockKeyhole aria-hidden="true" className="mr-1 inline-block h-5 w-5" />{te ? "ఫోన్ నంబర్ — •••••••••• (గోప్యతా రక్షణలో ఉంది)" : "Phone Number — •••••••••• (Protected & Locked)"}
            </h2>
            <p className="mt-1 text-[13px] text-rose-900 leading-relaxed">
              {te
                ? "Public profile/search లో phone number చూపించము. ప్రొఫైల్ యజమాని అంగీకరించాక అంగీకరించిన రిక్వెస్ట్‌ల పేజీలో సంప్రదింపు వివరాలు కనిపిస్తాయి; సెట్ చేసిన WhatsApp సందేశం లో కూడా ఉండవచ్చు. క్యూలో ఉందా, పంపిందా అనేది సందేశం చేరిందా చదివారా అనే నిర్ధారణ కాదు."
                : "Phone numbers are not shown in public profile/search. After owner acceptance, contact details appear in the request you sent and may also be included in a configured WhatsApp notification. Queue/send status does not confirm delivery or reading."}
            </p>
            {/* Three-step request flow — the same three facts the FAQ states,
                drawn as a connected track so the next action is obvious. */}
            <ol className="mv-flow mt-4">
              {[
                te ? "ఆసక్తి రిక్వెస్ట్ పంపండి — మొదటి 3 రిక్వెస్ట్‌లు ఉచితం" : "Send an interest — the first 3 requests are free",
                te ? "Profile owner రివ్యూ చేసి accept లేదా decline చేస్తారు" : "The profile owner reviews and accepts or declines",
                te ? "Accept తర్వాతే contact వివరాలు మీ ఖాతా పేజీలో" : "Contact details appear in your account only after acceptance",
              ].map((line, index) => (
                <li key={line} className="mv-flow__step" data-on={index === 0 ? "true" : undefined}>
                  <span className="mv-flow__dot" aria-hidden="true">{index + 1}</span>
                  <span className={te ? "telugu" : ""}>{line}</span>
                </li>
              ))}
            </ol>
            {unlocked ? (
              <div className="mt-4 rounded-2xl bg-emerald-600 p-4 text-center text-white">
                <p className="text-[12px] opacity-90">{te ? "✅ ప్రొఫైల్ యజమాని అంగీకరించాక సంప్రదింపు వివరాలు అందుబాటులో ఉంది. నంబర్ ఈ పేజీలో కనిపించదు — QR ద్వారా WhatsApp లో కొనసాగండి." : "✅ Contact access is available after owner acceptance. The number never appears on this page — continue on WhatsApp via the QR."}</p>
                <button type="button" onClick={() => void openContactQr()} disabled={contactBusy}
                  className="mt-2 rounded-xl bg-white px-5 py-2.5 text-sm font-bold text-emerald-700 disabled:opacity-60">
                  {contactBusy ? (te ? "QR తయారవుతోంది…" : "Creating the QR…") : (te ? "📇 Contact QR చూడండి" : "📇 View contact QR")}
                </button>
              </div>
            ) : null}
          {myTsapId && myTsapId !== loadedProfileId ? (
            <section className="mx-auto mt-4 max-w-3xl px-4" aria-label={te ? "పంపే సందేశం" : "Message to send"}>
              <label className="block text-[11px] font-bold text-slate-700" htmlFor="interest-note">
                {te ? "✍️ పంపే సందేశం (optional — మీరు నమోదు చేసిన వివరాల ఆధారంగానే సూచనలు)" : "✍️ Message to send (optional — suggestions come only from entered details)"}
              </label>
              <textarea
                id="interest-note"
                value={interestNote}
                onChange={(event) => setInterestNote(event.target.value.slice(0, 280))}
                rows={3}
                maxLength={280}
                placeholder={te ? "ఉదా: మీ profile చూశాను — వివరాలు నాకు సరిపోయాయి." : "e.g. I read your profile and the details suit what I am looking for."}
                className="mt-1.5 w-full rounded-2xl border border-slate-300 bg-white p-3 text-[13px] text-slate-800 focus:border-[#7A0C2E] focus:outline-none"
              />
            </section>
          ) : null}

            <div className="mt-4 flex flex-wrap gap-2">
              <button type="button" onClick={() => void sendInterest("traditional")} disabled={sending || Boolean(sentRequestId) || duplicateRequest || !shortlistSessionReady || loading}
                className="min-h-12 rounded-xl border border-[#7A0C2E] px-5 py-2.5 text-sm font-bold text-[#7A0C2E] transition hover:bg-rose-50 disabled:cursor-not-allowed disabled:opacity-60">
                {te ? "🙏 Template తో పంపు" : "🙏 Send with template"}
              </button>
              {unlocked ? (
                <button type="button" onClick={() => void openContactQr()} disabled={contactBusy}
                  className="rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60">
                  {contactBusy ? (te ? "QR తయారవుతోంది…" : "Creating the QR…") : (te ? "📇 సంప్రదింపు QR" : "📇 Contact QR")}
                </button>
              ) : (
                <>
                <button type="button" onClick={() => void doUnlock()} disabled={unlocking || !shortlistSessionReady || loading}
                  className="rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60">
                  {unlocking ? (te ? "చెక్ చేస్తున్నాం…" : "Checking access…") : (te ? "📞 అంగీకారం తర్వాత contact చూడండి" : "📞 Contact after acceptance")}
                </button>
                </>
              )}
              <Link href="/pricing" className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-bold text-slate-700">
                💳 {te ? "ప్లాన్లు, ధరలు" : "Plans and prices"}
              </Link>
            </div>
          {msg ? (
            <p aria-live="polite" className={`mt-4 rounded-2xl border p-3 text-sm font-semibold ${msg.ok ? "border-emerald-300 bg-emerald-50 text-emerald-900" : "border-amber-300 bg-amber-50 text-amber-900"}`}>
              {msg.text}
            </p>
          ) : null}

          </section>

          {sentRequestId ? <RequestTimeline requestId={sentRequestId} /> : null}

          {/* actions */}
          <section className="profile-tools mt-4 flex flex-wrap gap-2" aria-label={te ? "ప్రొఫైల్ tools మరియు భద్రత" : "Profile tools and safety"}>
            <Link
              href={`/biodata?id=${profile.tsap_id}`}
              className="rounded-xl gold-gradient px-4 py-2 text-sm font-black text-maroon hover:brightness-105 transition shadow-xs flex items-center gap-1.5"
            >
              <IdCard aria-hidden="true" className="h-4 w-4 shrink-0" />
              <span>{te ? "HD కలర్ బయోడేటా JPG" : "HD Color Biodata JPG"}</span>
            </Link>
            <button type="button" onClick={printBiodata} className="rounded-xl border border-amber-400 bg-amber-50 hover:bg-amber-100 px-4 py-2 text-sm font-bold text-[#7A0C2E] transition shadow-xs">
              <FileText aria-hidden="true" className="mr-1.5 inline-block h-4 w-4 align-middle" />{te ? "ప్రింట్ బయోడేటా" : "Print Biodata"}
            </button>
            <button type="button" onClick={() => void toggleSave()} disabled={!shortlistCanAct || shortlistSaving}
              className={`rounded-xl px-4 py-2 text-sm font-bold ${savedNow ? "bg-rose-100 text-rose-700" : "border border-slate-300 text-slate-700"}`}>
              <span className="mr-1.5 inline-flex align-middle" aria-hidden="true">{!shortlistSessionReady || ((!shortlistCanAct) && !shortlistError) || shortlistSaving ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Heart className="h-4 w-4" fill={savedNow ? "currentColor" : "none"} />}</span>
              {!shortlistSessionReady || ((!shortlistCanAct) && !shortlistError) ? (te ? "షార్ట్‌లిస్ట్ లోడ్ అవుతోంది…" : "Loading shortlist…") : shortlistSaving ? (te ? "షార్ట్‌లిస్ట్ సేవ్ అవుతోంది…" : "Updating shortlist…") : savedNow ? (te ? "షార్ట్‌లిస్ట్‌లో ఉంది" : "In shortlist") : (te ? "షార్ట్‌లిస్ట్" : "Shortlist")}
            </button>
            {shortlistError && <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 p-3 text-sm text-rose-900">
              <p>{te ? "షార్ట్‌లిస్ట్ లోడ్ కాలేదు. మార్చే ముందు మళ్లీ ప్రయత్నించండి." : "Could not load your shortlist. Retry before making changes."}</p>
              <button type="button" className="min-h-11 underline" onClick={() => setShortlistAttempt(value => value + 1)}>{te ? "షార్ట్‌లిస్ట్ మళ్లీ లోడ్ చేయండి" : "Retry loading shortlist"}</button>
            </div>}
            <button type="button" onClick={() => setShowProposalModal(true)} className="rounded-xl bg-green-600 hover:bg-green-700 px-4 py-2 text-sm font-bold text-white transition flex items-center gap-1.5 shadow-xs">
              <MessageCircle aria-hidden="true" className="h-4 w-4 shrink-0" />
              <span>{te ? "వాట్సాప్ ప్రపోజల్ షేర్" : "WhatsApp Proposal Share"}</span>
            </button>
            {String(myTsapId || "").toUpperCase() !== loadedProfileId ? (<>
            <button type="button" onClick={() => setSafetyPrompt(safetyPrompt === "block" ? "" : "block")} disabled={blocked || safetyPending || !shortlistSessionReady || loading} className="rounded-xl border border-rose-300 px-4 py-2 text-sm font-bold text-rose-700 disabled:opacity-50">
              <Ban aria-hidden="true" className="mr-1.5 inline-block h-4 w-4 align-middle" />{te ? "బ్లాక్ చేయండి" : "Block"}
            </button>
            <button type="button" onClick={() => setSafetyPrompt(safetyPrompt === "report" ? "" : "report")} disabled={reported || safetyPending || !shortlistSessionReady || loading} className="rounded-xl border border-amber-300 px-4 py-2 text-sm font-bold text-amber-800 disabled:opacity-50">
              <Flag aria-hidden="true" className="mr-1.5 inline-block h-4 w-4 align-middle" />{te ? "ఫిర్యాదు చేయండి" : "Report"}
            </button>
            </>) : null}
            <Link href="/safety" className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-bold text-slate-700"><ShieldCheck aria-hidden="true" className="mr-1.5 inline-block h-4 w-4 align-middle" />{te ? "భద్రతా సూచనలు" : "Safety tips"}</Link>
          </section>
          {safetyPrompt ? (
            <section role="group" aria-label={safetyPrompt === "block" ? (te ? "బ్లాక్ నిర్ధారణ" : "Confirm block") : (te ? "రిపోర్ట్ వివరాలు" : "Report details")} className="mt-3 rounded-2xl border border-slate-300 bg-white p-4 text-sm text-slate-800">
              {safetyPrompt === "block" ? (
                <p className="font-semibold">{te ? "ఈ ప్రొఫైల్‌ను బ్లాక్ చేయాలా? ఇద్దరి మధ్య contact ఆగిపోతుంది." : "Block this profile? Contact between you two will stop."}</p>
              ) : (
                <>
                  <label htmlFor="report-category" className="block font-semibold">{te ? "కారణం ఎంచుకోండి (తప్పనిసరి)" : "Choose a reason (required)"}</label>
                  <select id="report-category" value={reportCategory} onChange={(e) => setReportCategory(e.target.value)} className="mt-1 w-full rounded-xl border border-slate-300 bg-white p-2.5">
                    <option value="">{te ? "ఎంచుకోండి" : "Select"}</option>
                    {REPORT_REASONS.map((r) => <option key={r.v} value={r.v}>{te ? r.te : r.en}</option>)}
                  </select>
                  <label htmlFor="report-detail" className="mt-3 block font-semibold">{te ? "వివరాలు (ఐచ్ఛికం)" : "Details (optional)"}</label>
                  <textarea id="report-detail" value={reportDetail} onChange={(e) => setReportDetail(e.target.value.slice(0, 300))} rows={3} className="mt-1 w-full rounded-xl border border-slate-300 p-2.5" />
                  <p className="mt-1 text-xs text-slate-600">{te ? "ఫిర్యాదు రివ్యూ కోసం మాత్రమే. ఇది నిర్ధారణ కాదు." : "Reports go to review. A report is not a finding."}</p>
                </>
              )}
              <div className="mt-3 flex flex-wrap gap-2">
                <button type="button" onClick={() => void safetyAction(safetyPrompt)} disabled={safetyPending || (safetyPrompt === "report" && !reportCategory)} className="min-h-11 rounded-xl bg-[#7A0C2E] px-4 text-sm font-bold text-white disabled:opacity-50">
                  {safetyPrompt === "block" ? (te ? "అవును, బ్లాక్ చేయండి" : "Yes, block") : (te ? "రిపోర్ట్ పంపండి" : "Send report")}
                </button>
                <button type="button" onClick={() => setSafetyPrompt("")} className="min-h-11 rounded-xl border border-slate-300 px-4 text-sm font-bold text-slate-700">{te ? "రద్దు" : "Cancel"}</button>
              </div>
            </section>
          ) : null}


          <section className="mv-surface mv-surface--quiet mv-surface__body mt-4" aria-labelledby="profile-jathakam-note-title">
            <h2 id="profile-jathakam-note-title" className="text-base font-extrabold text-[#7A0C2E]">
              {te ? "🪐 జాతక సమాచారం" : "🪐 Jathakam information"}
            </h2>
            <p className="mt-2 text-[12px] leading-6 text-slate-700">
              {te
                ? "సభ్యులు నమోదు చేసిన star/rasi వివరాలను పూర్తి లేదా verify అయిన జాతకంగా చూపించము. నిజమైన పత్రం owner ఖాతాలో రివ్యూ కోసం మాత్రమే అప్‌లోడ్ చేయాలి."
                : "Member-entered star/rasi fields are not shown as a complete or verified horoscope. A real document can be submitted for review only from its owner account."}
            </p>
            <Link href="/porutham" className="mt-3 inline-flex min-h-10 items-center rounded-xl border border-[#7A0C2E]/25 px-3 py-2 text-xs font-bold text-[#7A0C2E]">
              {te ? "జాతక రివ్యూ గురించి తెలుసుకోండి" : "Learn about Jathakam review"} →
            </Link>
          </section>

          {loadedProfileId ? <SharedBirthDetails tsapId={loadedProfileId} te={te} /> : null}

          {myTsapId && loadedProfileId && myTsapId !== loadedProfileId ? (
            <ProfileInsights viewerId={myTsapId} profileId={loadedProfileId} />
          ) : null}

          {myTsapId && profile.tsap_id === myTsapId && Object.keys(quality?.sections || {}).length ? (
            <section className="mv-surface mv-surface__body mt-4">
              <h2 className="text-sm font-bold text-slate-800">📝 {te ? `మీ ప్రొఫైల్ వివరాలు: ${quality?.percent}%` : `Your profile fields: ${quality?.percent}%`}</h2>
              <p className="mt-1 text-[11px] text-slate-500">{te ? "ఇది నింపిన ఫీల్డ్‌ల శాతం మాత్రమే; గుర్తింపు లేదా జత సరిపోలిక స్కోరు కాదు." : "This measures completed fields only; it is not an identity or compatibility score."}</p>
              <div className="mt-2 grid grid-cols-2 gap-2 text-[12px] sm:grid-cols-4">
                {Object.entries(quality.sections as Record<string, Row>).map(([k, v]) => (
                  <div key={k} className="rounded-xl bg-slate-50 p-2">
                    <p className="font-semibold capitalize text-slate-700">{k}</p>
                    <p className="text-slate-500">{v.percent}%</p>
                  </div>
                ))}
              </div>
              {Array.isArray(importantNotes) && importantNotes.length ? (
                <p className="mt-2 text-[12px] text-amber-800">{(importantNotes as string[]).slice(0, 3).join(" · ")}</p>
              ) : null}
            </section>
          ) : null}

          <ProfileRail kind="similar" profileId={profile.tsap_id} />

          <p className="mt-4 text-center text-[11px] text-slate-500">
            🔐 {te
              ? (data.consent_note_telugu || "సంప్రదింపు వివరాలు consent flow తర్వాత మాత్రమే పంచుకోబడతాయి; స్వతంత్రంగా వెరిఫై చేయండి.")
              : apiDisplayMessage({ message_en: data.consent_note_en, message: data.consent_note, message_telugu: data.consent_note_telugu }, false, "Contact details follow the consent flow. Verify independently; this site cannot control external sharing.")}
          </p>

          {/* Consent-gated contact access and request-credit purchase flow */}
          <QuickUnlockModal
            isOpen={showUnlockModal}
            onClose={() => setShowUnlockModal(false)}
            target={profile.tsap_id ? {
              tsap_id: String(profile.tsap_id),
              full_name: profile.full_name,
              gender: profile.gender,
              age: profile.age,
              caste: profile.caste,
              district: profile.district,
              job: profile.job,
              photo_url: profile.photo_url,
            } : null}
            onUnlocked={(p) => setUnlocked(p)}
          />

          {/* 💌 Direct WhatsApp Proposal Modal */}
          <WhatsAppProposalModal
            isOpen={showProposalModal}
            onClose={() => setShowProposalModal(false)}
            profile={profile.tsap_id ? {
              tsap_id: String(profile.tsap_id),
              full_name: profile.full_name,
              gender: profile.gender,
              age: profile.age,
              height: profile.height,
              caste: profile.caste,
              sub_caste: profile.sub_caste,
              gothram: profile.gothram,
              star: profile.star,
              rasi: profile.rasi,
              education: profile.education,
              job: profile.job,
              company: profile.company,
              salary: profile.salary,
              district: profile.district,
              state: profile.state,
              marital_status: profile.marital_status,
              father_name: profile.father_name,
              photo_url: profile.photo_url,
            } : null}
          />
          {/* 🔒 Contact QR dialog — token-only. The QR encodes a resolve URL on
              this site (never the number), stays valid 5 minutes, works once. */}
          {showContactQr ? (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="dialog" aria-modal="true"
              aria-label={te ? "సంప్రదింపు QR" : "Contact QR"}
              onClick={() => setShowContactQr(false)}>
              <div className="w-full max-w-sm rounded-3xl bg-white p-6 text-center shadow-2xl" onClick={(event) => event.stopPropagation()}>
                <p className="text-base font-extrabold text-slate-800">{te ? "📇 సంప్రదింపు QR" : "📇 Contact QR"}</p>
                <p className="mt-1 text-[12px] text-slate-600">
                  {te
                    ? "ఈ QR లో ఫోన్ నంబర్ లేదు — ఈ సైట్ యొక్క సురక్షిత లింక్ మాత్రమే. ఇది 5 నిమిషాలు చెల్లుంది, ఒక్కసారే పని చేస్తుంది. మీరు WhatsApp లో సంభాషణ కొనసాగిస్తారని ఇది మీ సమ్మతి."
                    : "This QR holds no phone number — only a secure link on this site. It stays valid for 5 minutes and works once. Continuing the conversation on WhatsApp is your consent."}
                </p>
                {contactSvg && contactSecondsLeft > 0 && !contactUsed ? (
                  <div className="mx-auto mt-4 w-fit rounded-2xl border border-slate-200 bg-white p-3"
                    // SVG is generated locally by the bundled qrcode package from a
                    // resolve URL we built above — not user content.
                    dangerouslySetInnerHTML={{ __html: contactSvg }} />
                ) : (
                  <div className="mx-auto mt-4 flex h-56 w-56 items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 text-[12px] text-slate-500">
                    {contactUsed
                      ? (te ? "ఈ QR వాడేశారు — కొత్తది తీయండి." : "This QR was used — create a fresh one.")
                      : (te ? "గడువు ముగిసింది — కొత్త QR తీయండి." : "Expired — create a fresh QR.")}
                  </div>
                )}
                <p className="mt-3 text-[13px] font-bold text-slate-700" aria-live="polite">
                  {contactSecondsLeft > 0 && !contactUsed
                    ? (te ? `⏳ మిగిలిన సమయం: ${Math.floor(contactSecondsLeft / 60)}:${String(contactSecondsLeft % 60).padStart(2, "0")}` : `⏳ Time left: ${Math.floor(contactSecondsLeft / 60)}:${String(contactSecondsLeft % 60).padStart(2, "0")}`)
                    : null}
                </p>
                {contactError ? <p className="mt-2 text-[12px] font-semibold text-red-600">{contactError}</p> : null}
                <div className="mt-4 flex flex-col gap-2">
                  {contactSecondsLeft > 0 && !contactUsed ? (
                    <button type="button" onClick={() => void redeemContactQr()} disabled={contactRedeeming}
                      className="rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60">
                      {contactRedeeming ? (te ? "ఓపెన్ అవుతోంది…" : "Opening…") : (te ? "💬 WhatsApp ఓపెన్ చేయండి" : "💬 Open WhatsApp")}
                    </button>
                  ) : (
                    <button type="button" onClick={() => { setShowContactQr(false); void openContactQr(); }} disabled={contactBusy}
                      className="rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60">
                      {te ? "🔄 కొత్త QR తీయండి" : "🔄 Create a fresh QR"}
                    </button>
                  )}
                  <button type="button" onClick={() => setShowContactQr(false)}
                    className="rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-bold text-slate-700">
                    {te ? "మూసివేయండి" : "Close"}
                  </button>
                </div>
              </div>
            </div>
          ) : null}
        </>
      ) : null}
    </div>
  );
}


/**
 * The birth bundle a member has chosen to share with THIS viewer.
 *
 * The route behind it (GET /api/profile/{id}/birth-details) answers an ungranted viewer
 * and a blocked one with the same 403 and the same bytes, so there is nothing here to
 * tell apart. That is why an ungranted viewer renders NOTHING - no placeholder, no "no
 * access", no empty frame. A withheld field would disclose that the field exists, which
 * is a different thing from what the member agreed to share, and a 403 is an ordinary
 * absence rather than an error to report.
 */
/**
 * A birth date as a person writes it, not as a machine stores it.
 *
 * The route returns the calendar date the member entered ("1998-05-12"). Rendering it
 * raw puts an ISO string in front of a family reading jathakam, and the rest of the site
 * already formats dates the member's way - the erasure deadline on /me and the saved
 * search timestamps both go through toLocaleDateString with en-IN / te-IN. This follows
 * that, with timeZone pinned to UTC: a bare calendar date parsed as local time and
 * formatted in the viewer's zone can slip a day backwards for a viewer west of Greenwich,
 * which on a birth date is a wrong fact rather than a formatting preference.
 */
function birthDateLabel(raw: string, te: boolean): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(raw.trim());
  if (!match) return raw;
  const parsed = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
  if (Number.isNaN(parsed.getTime())) return raw;
  try {
    return parsed.toLocaleDateString(te ? "te-IN" : "en-IN", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  } catch {
    return raw;
  }
}

const SHARED_BIRTH_FIELDS: Array<[string, string, string]> = [
  ["star", "Star", "నక్షత్రం"],
  ["rasi", "Rasi", "రాశి"],
  ["gothram", "Gothram", "గోత్రం"],
  ["dosham", "Dosham", "దోషం"],
  ["dob", "Date of birth", "పుట్టిన తేదీ"],
  ["birth_time", "Birth time", "పుట్టిన సమయం"],
  ["birth_place", "Birth place", "పుట్టిన స్థలం"],
];

function SharedBirthDetails({ tsapId, te }: { tsapId: string; te: boolean }) {
  const [shared, setShared] = useState<{ values: Array<[string, string]>; note: string } | null>(null);
  useEffect(() => {
    let alive = true;
    if (!tsapId) return;
    void apiGet<{ birth_details?: Record<string, unknown>; shared_with_viewer?: boolean; note_en?: string; note_telugu?: string }>(
      `/api/profile/${encodeURIComponent(tsapId)}/birth-details`,
    ).then(({ ok, data }) => {
      // ok is false for the 403 an ungranted or blocked viewer gets, and for a 404. Both
      // are "nothing to show", never an error state.
      if (!alive || !ok || !data?.shared_with_viewer || !data.birth_details) return;
      const details = data.birth_details;
      const values = SHARED_BIRTH_FIELDS
        .map(([key, en, tel]) => {
          const raw = String(details[key] ?? "").trim();
          return [te ? tel : en, key === "dob" ? birthDateLabel(raw, te) : raw] as [string, string];
        })
        .filter(([, value]) => value);
      if (!values.length) return;
      setShared({ values, note: te ? String(data.note_telugu || "") : String(data.note_en || "") });
    }).catch(() => { /* no grant, no block: nothing to say */ });
    return () => { alive = false; };
  }, [tsapId, te]);
  if (!shared) return null;
  return (
    <section className="mv-surface mv-surface__body mt-4" aria-labelledby="profile-shared-birth-title">
      <h2 id="profile-shared-birth-title" className="text-base font-extrabold text-[#7A0C2E]">
        {te ? "🪔 మీతో పంచుకున్న జాతక వివరాలు" : "🪔 Birth details shared with you"}
      </h2>
      <dl className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
        {shared.values.map(([label, value]) => (
          <div key={label} className="min-w-0 rounded-xl border border-[#D4AF37]/40 bg-[#fffaf3] px-3 py-2">
            <dt className="text-[11px] font-bold text-slate-600">{label}</dt>
            <dd className="break-words text-sm font-extrabold text-[#3A0616]">{value}</dd>
          </div>
        ))}
      </dl>
      {shared.note ? <p className="mt-2 text-[11px] leading-5 text-slate-600">{shared.note}</p> : null}
    </section>
  );
}
