"use client";

/**
 * 👑 MANA VIVAHA — FLIPKART/AMAZON GRADE ADVANCED MULTI-SELECT MATCHES (V5)
 * =========================================================================
 * • Multi-select faceted filtering (Castes, Sub-castes, Districts, Educations, Jobs, Nakshatras, Marital, Dosham)
 * • Instant search inside Castes and Districts checklists (Telugu & English)
 * • Dynamic Sub-castes generator based on selected Castes
 * • Dual Age & Height Range sliders, Salary quick chips
 * • Mobile Flipkart/Myntra style bottom-sheet filter drawer with category tabs
 * • Active filter chips with instant [x] dismiss and Clear All
 * • Member-entered profile details with no synthetic compatibility percentage
 * • Consent-gated contact flow; support destinations appear only when configured
 */
import "./workspace.css";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import Link from "@/components/LocaleLink";
import Image from "next/image";
import { Baby, Bell, Bookmark, Briefcase, Building2, Cake, Camera, ChevronRight, ClipboardList, Crown, Eye, FileText, Gem, Globe, Globe2, Heart, House, IdCard, IndianRupee, Landmark, Languages, Laptop, LoaderCircle, Lock, LogIn, MapPin, Moon, Phone, Search, SlidersHorizontal, Star, Target, UserRound, Waves, X } from "lucide-react";
import { WhatsAppIcon } from "@/components/BrandIcons";
import {
  CASTES,
  CASTE_SUBCASTES,
  COMMUNITIES_BY_RELIGION,
  CASTE_TELUGU,
  DISTRICTS_BY_STATE,
  DISTRICT_TELUGU,
  EDUCATIONS,
  EDUCATION_TELUGU,
  HEIGHTS,
  MARITAL_STATUS_FILTER_OPTIONS,
  CHILDREN_FILTER_OPTIONS,
  isNeverMarriedStatus,
  NAKSHATRAS,
  RASIS,
  RELIGIONS,
  SALARIES_DETAILED,
  TS_DISTRICTS,
  AP_DISTRICTS,
  WORK_TYPES,
  WORK_TYPE_TELUGU,
  heightLabel,
  stateFullName,
  isSecondMarriageStatus,
  secondMarriageLabel,
  sortUniqueOptions,
  isGroomGender,
  isHomemakerOccupation,
} from "@/lib/telugu-data";
import { SITE_CONFIG } from "@/lib/site-config";
import { DEFAULT_MATCH_FILTERS, parseMatchFilters } from "@/lib/match-filter-query.mjs";
import { salaryAmountLabel, salaryCeilingLabel, salaryFloorLabel } from "@/lib/salary-labels.mjs";
import { englishBracket } from "@/lib/language-bracket.mjs";
import { REASON_DISCLAIMER, matchReasons, relaxSuggestions, widenedAgeLabel } from "@/lib/match-reasons.mjs";
import { dietSummary, summarizeSavedSearch } from "@/lib/saved-search-summary.mjs";
import ProfileRail from "@/components/ProfileRail";
import { mergeMatchPages } from "@/lib/match-results.mjs";
import { readMatchPage } from "@/lib/match-response";
import QuickLead from "@/components/QuickLead";
import { useSession } from "@/lib/auth";
import { apiDisplayMessage, apiFetch, apiGet, apiPost, authHeaders, readApiJson } from "@/lib/api";
import { firstName } from "@/lib/names";
import TopPicks from "@/components/TopPicks";
import FitMatchesPanel from "@/components/FitMatchesPanel";
import { fitPanelEnabled } from "@/lib/match-fit-copy.mjs";
import { Duo, duo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import SceneStage from "@/components/SceneStage";
import Tilt3D from "@/components/Tilt3D";
import DistrictAdBanner from "@/components/DistrictAdBanner";
import QuickUnlockModal from "@/components/QuickUnlockModal";
import WhatsAppProposalModal from "@/components/WhatsAppProposalModal";
import CategorizedMatchesBar from "@/components/CategorizedMatchesBar";
import { PillScroller } from "@/components/ui";

type Row = Record<string, any>;
type SaveNotice = { tone: "success" | "error"; text: string; needsLogin?: boolean; canRetry?: boolean; showShortlist?: boolean };
type SavedSearchItem = { search_id: string; name: string; filters: Row; alert?: boolean; alert_consent_at?: string; new_matches?: number; created_at?: string };
type SavedSearchNotice = { tone: "success" | "error"; text: string; canRetry?: boolean };

function maritalFilterValues(value: unknown): string[] {
  return String(value ?? "").split(",").map((status) => status.trim()).filter(Boolean);
}

function hasChildrenRelevantMaritalFilter(value: unknown): boolean {
  return maritalFilterValues(value).some((status) => !isNeverMarriedStatus(status));
}

function isMaritalFilterOptionSelected(selected: unknown, optionValue: string): boolean {
  const values = maritalFilterValues(selected);
  return isNeverMarriedStatus(optionValue)
    ? values.some(isNeverMarriedStatus)
    : values.some((status) => status.toLowerCase() === optionValue.toLowerCase());
}

function recordedCheckBadge(profile: Row, te: boolean) {
  const raw = String(profile?.verification || profile?.verification_level || "").toLowerCase();
  const level = ["phone", "photo", "id"].includes(raw)
    ? raw
    : profile?.id_verified ? "id" : profile?.photo_verified ? "photo" : profile?.phone_verified ? "phone" : "";
  if (level === "phone") return { icon: <Phone aria-hidden="true" className="mr-0.5 inline h-2.5 w-2.5" />, label: te ? "ఫోన్ OTP" : "Phone OTP", title: te ? "OTP ఈ phone number యూజ్‌ను మాత్రమే కన్ఫర్మ్ చేస్తుంది." : "OTP confirms access to this phone number only." };
  if (level === "photo") return { icon: <Camera aria-hidden="true" className="mr-0.5 inline h-2.5 w-2.5" />, label: te ? "ఫోటో రివ్యూ" : "Photo review", title: te ? "పంపిన ఫోటో రివ్యూ మాత్రమే; గుర్తింపు లేదా liveness check కాదు." : "Review of the submitted photo only; not an identity or liveness check." };
  if (level === "id") return { icon: <IdCard aria-hidden="true" className="mr-0.5 inline h-2.5 w-2.5" />, label: te ? "ID రివ్యూ" : "ID review", title: te ? "గవర్నమెంట్ ID రివ్యూ status మాత్రమే; ఇతర profile వివరాలు వెరిఫై చేయము." : "Government ID review status only; other profile details are not verified." };
  return null;
}
const MATCH_PAGE_SIZE = 24;
// The ceilings the maximum select offers. The wording comes from
// salaryCeilingLabel so the chip and the option cannot drift apart.
const SALARY_CEILING_VALUES = [0, 500_000, 1_000_000, 2_000_000, 5_000_000, 10_000_000] as const;


const SORTS = [
  { v: "new", l: "Recently added", lTe: "ఇటీవల జోడించినవి" },
  { v: "age", l: "Age (low to high)", lTe: "వయస్సు (తక్కువ నుండి)" },
  { v: "boosted", l: "Promoted", lTe: "ప్రమోట్ చేసినవి" },
];

const DEFAULT_FILTERS: Row = DEFAULT_MATCH_FILTERS;

// The language rule for list values, so a future patch cannot invent a third
// behaviour (WT-02):
//   Telugu page  - a value shows its Telugu name, and carries the English name
//                  in brackets ONLY when it has no Telugu name at all.
//   English page - English alone. A value must never repeat itself in brackets,
//                  and Telugu appears there only as the brand and as the
//                  language switcher's own label.
const ALL_DISTRICTS_COMBINED = sortUniqueOptions([
  ...TS_DISTRICTS,
  ...AP_DISTRICTS,
  ...(DISTRICTS_BY_STATE.Other || []),
  "USA / NRI",
  "Other",
]);

// 🏛️💍 state full-name (Telangana/Andhra Pradesh) badge + second-marriage-only
// badge helpers ippudu @/lib/telugu-data lo shared (matches + second-marriage +
// search/profile pages anni consistent ga fix avvadaniki).
const stateLabel = (stateRaw: string | undefined | null, te: boolean) => stateFullName(stateRaw, te);
const isSecondMarriage = isSecondMarriageStatus;

export default function MatchesPage({ signedOutCountSlot }: { signedOutCountSlot?: ReactNode } = {}) {
  const { lang } = useLang();
  const te = lang === "te";
  const { tsapId: myTsapId, authenticated: sessionAuthenticated, ready: sessionReady } = useSession();
  // The session probe decides what this page shows first, and both audiences
  // must see their own state on the first frame: neither the gate nor a result
  // card may flash for the other one (STA-04). Until the probe answers the page
  // renders a neutral skeleton, and the word "searching" is not used, because
  // nothing is being searched yet (MT-01).
  const sessionPending = !sessionReady;
  const signedOut = sessionReady && !sessionAuthenticated;
  // The filter panel is the largest block of markup on the site: every caste,
  // district, education, occupation and astrology option, in both languages.
  // It is not rendered until the session resolves, so a visitor is never sent
  // ~200 KB of controls before the page knows who they are (WT-01). Filters stay
  // available to a signed-out visitor, because the panel appears as soon as the
  // probe answers; only the results are gated (MT-04).
  const showFilterUI = sessionReady;
  const displayProfileValue = (value: unknown) => {
    const text = String(value ?? "").trim();
    return te ? text : apiDisplayMessage({ message_en: text }, false, "");
  };
  const displayMaritalStatus = (value: unknown) => {
    const normalized = String(value ?? "").trim().toLowerCase();
    if (!te) {
      if (["pelli kaledu", "never married", "single"].includes(normalized)) return "Never married";
      if (["vivaha bandham", "married"].includes(normalized)) return "Married";
      if (["widow", "widower", "widowed", "vithanthuvu", "vidava"].includes(normalized)) return "Widowed";
      if (["awaiting divorce", "divorce pending"].includes(normalized)) return "Divorce pending";
      if (["divorced", "separated"].includes(normalized)) return normalized.replace(/^\\w/, (letter) => letter.toUpperCase());
    }
    return displayProfileValue(value);
  };

  const [filters, setFilters] = useState<Row>(DEFAULT_FILTERS);
  // Religion first. Star, rasi and dosham are Hindu-only fields, so they are not
  // offered at all unless the religion filter is Hindu, and changing the religion
  // away from Hindu clears them instead of leaving a stale value the results would
  // quietly filter on (FLT-05).
  const hinduSelected = String(filters.religion || "").trim() === "Hindu";
  const [ageAdjusted, setAgeAdjusted] = useState(false);
  const [personalFilterNote, setPersonalFilterNote] = useState("");
  const [heightAdjusted, setHeightAdjusted] = useState(false);
  const [salaryAdjusted, setSalaryAdjusted] = useState(false);
  const [sort, setSort] = useState<string>("new");
  const [rows, setRows] = useState<Row[]>([]);
  const [signinRequired, setSigninRequired] = useState(false);
  const [total, setTotal] = useState<number>(0);
  const [nextOffset, setNextOffset] = useState(0);
  const [loading, setLoading] = useState<boolean>(true);
  const [searchPending, setSearchPending] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState(false);
  const [requestError, setRequestError] = useState<boolean>(false);
  // STA-03: what actually failed. 0 means the request never got an answer
  // (timeout or dropped connection); anything else is the server's own status.
  const [requestErrorStatus, setRequestErrorStatus] = useState<number>(0);
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [savedIds, setSavedIds] = useState<string[]>([]);
  const [savedLoaded, setSavedLoaded] = useState(false);
  const [savedLoadAttempt, setSavedLoadAttempt] = useState(0);
  const [savingId, setSavingId] = useState("");
  const [saveNotice, setSaveNotice] = useState<SaveNotice | null>(null);
  const [savedSearches, setSavedSearches] = useState<SavedSearchItem[]>([]);
  const [savedSearchesLoaded, setSavedSearchesLoaded] = useState(false);
  const [savedSearchesLoadError, setSavedSearchesLoadError] = useState(false);
  const [savedSearchLoadAttempt, setSavedSearchLoadAttempt] = useState(0);
  const [savedSearchPanelOpen, setSavedSearchPanelOpen] = useState(false);
  const [saveSearchDialogOpen, setSaveSearchDialogOpen] = useState(false);
  const [saveSearchName, setSaveSearchName] = useState("");
  const [savingSearch, setSavingSearch] = useState(false);
  const saveSearchAttempt = useRef<{ signature: string; key: string } | null>(null);
  const [savedSearchNotice, setSavedSearchNotice] = useState<SavedSearchNotice | null>(null);
  const [confirmDeleteSearchId, setConfirmDeleteSearchId] = useState("");
  const [deletingSearchId, setDeletingSearchId] = useState("");
  const [turningOffAlertId, setTurningOffAlertId] = useState("");
  const [sheet, setSheet] = useState<boolean>(false);
  // The filter drawer is a modal dialog on a phone, so it behaves like one: focus
  // moves into it when it opens, stays inside it while it is open, Escape closes
  // it, and closing puts focus back on the button that opened it (main, 2026-12-16).
  // Before this, focus stayed on the trigger, Tab walked into the Sort select
  // behind the drawer, and Escape did nothing, so a keyboard user was operating a
  // page they could not see.
  const filterTriggerRef = useRef<HTMLButtonElement | null>(null);
  const filterSheetRef = useRef<HTMLDivElement | null>(null);
  const closeFilterSheet = useCallback(() => {
    setSheet(false);
    // The trigger is still in the document behind the drawer; returning focus to
    // it is what makes the drawer feel closed rather than vanished.
    requestAnimationFrame(() => filterTriggerRef.current?.focus());
  }, []);

  useEffect(() => {
    if (!sheet) return;
    const node = filterSheetRef.current;
    const focusables = () => Array.from(
      node?.querySelectorAll<HTMLElement>(
        'button:not([disabled]), select:not([disabled]), input:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])',
      ) ?? [],
    ).filter((element) => element.offsetParent !== null);
    const first = focusables()[0];
    (first ?? node)?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        closeFilterSheet();
        return;
      }
      if (event.key !== "Tab" || !node) return;
      const items = focusables();
      if (items.length === 0) return;
      const firstItem = items[0];
      const lastItem = items[items.length - 1];
      const active = document.activeElement as HTMLElement | null;
      if (event.shiftKey && (active === firstItem || !node.contains(active))) {
        event.preventDefault();
        lastItem.focus();
      } else if (!event.shiftKey && (active === lastItem || !node.contains(active))) {
        event.preventDefault();
        firstItem.focus();
      }
    };
    document.addEventListener("keydown", onKeyDown, true);
    return () => document.removeEventListener("keydown", onKeyDown, true);
  }, [sheet, closeFilterSheet]);
  // Where the sign-in link sends the visitor back to: this page with the filters
  // they have chosen. Set from the address bar once it is mirrored there, so a
  // server render never guesses a URL (MT-04).
  const [returnHref, setReturnHref] = useState("/matches");
  const [urlReady, setUrlReady] = useState(false);
  const [unlockTarget, setUnlockTarget] = useState<Row | null>(null);
  const [proposalTarget, setProposalTarget] = useState<Row | null>(null);

  // In-filter search state
  const [casteSearch, setCasteSearch] = useState("");
  const [districtSearch, setDistrictSearch] = useState("");
  const [educationSearch, setEducationSearch] = useState("");
  const [mobileFilterTab, setMobileFilterTab] = useState<"basic" | "caste" | "location" | "career" | "astro">("basic");

  const reqId = useRef(0);
  const matchesAbortRef = useRef<AbortController | null>(null);

  // Hydrate every supported filter from the submitted search URL on mount.
  useEffect(() => {
    if (typeof window === "undefined") return;
    const initial: Row = parseMatchFilters(window.location.search);
    if (!hasChildrenRelevantMaritalFilter(initial.marital_status)) initial.children = "";
    setFilters(initial);
    // Only now may the page write the URL back: before this the filter state is
    // still the defaults, and mirroring them would erase the link it was opened with.
    setUrlReady(true);
  }, []);

  // Shortlist state belongs to the authenticated account, never localStorage.
  // This avoids a heart icon that only looked saved until navigation/reload and
  // keeps private member preferences out of a second browser-side data store.
  useEffect(() => {
    if (!sessionReady) return;
    let active = true;
    if (!myTsapId || !sessionAuthenticated) {
      setSavedIds([]);
      setSaveNotice(null);
      setSavedLoaded(true);
      return () => { active = false; };
    }

    setSavedLoaded(false);
    setSaveNotice(null);
    apiGet<{ saved?: Array<{ profile?: { tsap_id?: string } }> }>(
      `/api/saved/${encodeURIComponent(myTsapId)}`,
    ).then(({ ok, data, needsLogin }) => {
      if (!active) return;
      if (!ok || !Array.isArray(data?.saved)) {
        setSaveNotice({
          tone: "error",
          text: needsLogin
            ? (te ? "మీ షార్ట్‌లిస్ట్ చూడటానికి మళ్లీ login చేయండి." : "Sign in again to load your shortlist.")
            : (te ? "షార్ట్‌లిస్ట్ లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Could not load your shortlist. Please retry."),
          needsLogin,
          canRetry: !needsLogin,
        });
        return;
      }
      setSavedIds(data.saved.map((item) => String(item.profile?.tsap_id || "").trim()).filter(Boolean));
      setSavedLoaded(true);
    }).catch(() => {
      if (!active) return;
      setSaveNotice({
        tone: "error",
        text: te ? "షార్ట్‌లిస్ట్ లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Could not load your shortlist. Please retry.",
        canRetry: true,
      });
    });

    return () => { active = false; };
  }, [myTsapId, savedLoadAttempt, sessionReady, sessionAuthenticated, te]);

  useEffect(() => {
    if (!sessionReady) return;
    let active = true;
    if (!myTsapId || !sessionAuthenticated) {
      setSavedSearches([]);
      setSavedSearchesLoaded(true);
      setSavedSearchesLoadError(false);
      setSavedSearchNotice(null);
      return () => { active = false; };
    }

    setSavedSearchesLoaded(false);
    setSavedSearchesLoadError(false);
    setSavedSearches([]);
    setSavedSearchNotice(null);
    apiGet<{ searches?: SavedSearchItem[] }>(`/api/saved-searches/${encodeURIComponent(myTsapId)}`)
      .then(({ ok, data, needsLogin, errorTelugu }) => {
        if (!active) return;
        if (!ok || !Array.isArray(data?.searches)) {
          setSavedSearchesLoadError(true);
          setSavedSearchNotice({
            tone: "error",
            text: errorTelugu || (needsLogin
              ? (te ? "సేవ్ చేసిన searches చూడటానికి మళ్లీ login చేయండి." : "Sign in again to load saved searches.")
              : (te ? "Saved searches లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Could not load saved searches. Please retry.")),
            canRetry: !needsLogin,
          });
          return;
        }
        setSavedSearchesLoadError(false);
        setSavedSearches(data.searches);
      })
      .catch(() => {
        if (!active) return;
        setSavedSearchesLoadError(true);
        setSavedSearchNotice({
          tone: "error",
          text: te ? "Saved searches లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Could not load saved searches. Please retry.",
          canRetry: true,
        });
      })
      .finally(() => { if (active) setSavedSearchesLoaded(true); });

    return () => { active = false; };
  }, [myTsapId, savedSearchLoadAttempt, sessionReady, sessionAuthenticated, te]);

  const [prefLoading, setPrefLoading] = useState(false);
  const [prefApplied, setPrefApplied] = useState(false);

  const applySavedPreferences = async () => {
    try {
      const myId = myTsapId;
      if (!sessionReady || !sessionAuthenticated || !myId) {
        alert(te ? "మీరు సేవ్ చేసిన ప్రాధాన్యతలను లోడ్ చేయడానికి ముందుగా లాగిన్ అవ్వండి లేదా రిజిస్టర్ చేసుకోండి." : "Sign in or register to load your saved preferences.");
        return;
      }
      setPrefLoading(true);
      setPrefApplied(false);
      setSaveNotice(null);
      // 🛡️ P0 security fix: /api/profile/preferences now requires the owner's token.
      const res = await fetch(`/api/profile/preferences?tsap_id=${encodeURIComponent(myId)}`, { headers: authHeaders() });
      const data = await readApiJson(res);
      if (res.ok && data?.preferences) {
        const p = data.preferences;
        setFilters((prev) => ({
          ...prev,
          caste: p.caste_no_bar ? "" : (p.castes || []).join(","),
          sub_caste: (p.sub_castes || []).join(","),
          education: (p.educations || []).join(","),
          job: (p.jobs || []).join(","),
          district: (p.districts || []).join(","),
          age_min: p.age_min || 18,
          age_max: p.age_max || 60,
          height_min: p.height_min || "",
          height_max: p.height_max || "",
          marital_status: (p.marital_statuses || []).join(","),
          children: "",
        }));
        setPrefApplied(true);
      } else {
        setSaveNotice({ tone: "error", text: te ? "సేవ్ చేసిన ప్రిఫరెన్సెస్ లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Saved preferences could not be loaded. Please retry." });
      }
    } catch {
      setSaveNotice({ tone: "error", text: te ? "సేవ్ చేసిన ప్రిఫరెన్సెస్ లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Saved preferences could not be loaded. Please retry." });
    } finally {
      setPrefLoading(false);
    }
  };

  const setF = (key: string, val: any) => {
    setFilters((prev) => {
      if (key === "marital_status") {
        return {
          ...prev,
          marital_status: val,
          ...(hasChildrenRelevantMaritalFilter(val) ? {} : { children: "" }),
        };
      }
      // 🏡 Searching for a Groom can never return a homemaker profile, so the
      // filter is dropped the moment Groom is chosen instead of silently
      // emptying the results.
      if (key === "gender" && isGroomGender(val)) {
        const jobs = String(prev.job || "")
          .split(",")
          .map((entry) => entry.trim())
          .filter(Boolean)
          .filter((entry) => !isHomemakerOccupation(entry));
        return { ...prev, gender: val, job: jobs.join(",") };
      }
      return { ...prev, [key]: val };
    });
  };

  const setAgeRange = (key: "age_min" | "age_max", value: number) => {
    const min = key === "age_min" ? value : Number(filters.age_min);
    const max = key === "age_max" ? value : Number(filters.age_max);
    const adjusted = min > max;
    setAgeAdjusted(adjusted);
    setFilters((prev) => ({ ...prev, [key]: value, ...(adjusted ? { [key === "age_min" ? "age_max" : "age_min"]: value } : {}) }));
  };

  const ageControls = <div className="space-y-2">
    <div className="grid grid-cols-2 gap-2">
      {(["age_min", "age_max"] as const).map((key) => <label key={key} className="block min-w-0 space-y-1 text-xs font-bold text-slate-800">
        <span>{key === "age_min" ? (te ? "కనిష్ఠ వయస్సు" : "Min Age") : (te ? "గరిష్ఠ వయస్సు" : "Max Age")}</span>
        <select aria-label={key === "age_min" ? (te ? "కనిష్ఠ వయస్సు" : "Min Age") : (te ? "గరిష్ఠ వయస్సు" : "Max Age")} value={filters[key]} onChange={(e) => setAgeRange(key, Number(e.target.value))} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-2 text-sm">
          {Array.from({ length: 43 }, (_, i) => i + 18).map((age) => <option key={age} value={age}>{age}</option>)}
        </select>
      </label>)}
    </div>
    {ageAdjusted && <p role="status" className="text-xs leading-relaxed text-amber-900">{te ? "కనిష్ఠ వయస్సు Max Ageను మించకూడదు. రెండు పరిమితులను సమానంగా మార్చాం." : "Minimum age cannot exceed maximum age. Both limits have been set to the selected age."}</p>}
  </div>;

  const setRangeFilter = (key: "salary_min" | "salary_max" | "height_min" | "height_max", value: number | string) => {
    if (key === "height_min" || key === "height_max") {
      const minIndex = HEIGHTS.indexOf(String(key === "height_min" ? value : filters.height_min || ""));
      const maxIndex = HEIGHTS.indexOf(String(key === "height_max" ? value : filters.height_max || ""));
      setHeightAdjusted(minIndex >= 0 && maxIndex >= 0 && minIndex > maxIndex);
    }
    setFilters((prev) => {
      const next = { ...prev, [key]: value };
      if (key === "salary_min" || key === "salary_max") {
        const min = Number(next.salary_min || 0);
        const max = Number(next.salary_max || 0);
        // Minimum above maximum is corrected to the value just chosen, the way age
        // and height already are. It used to clear the other bound instead, which
        // silently widened the search to "any salary" and dropped the member's own
        // maximum off the form with no explanation (FLT-03).
        const adjusted = min > 0 && max > 0 && min > max;
        setSalaryAdjusted(adjusted);
        if (adjusted) {
          next.salary_min = value;
          next.salary_max = value;
        }
      } else {
        const minIndex = HEIGHTS.indexOf(String(next.height_min || ""));
        const maxIndex = HEIGHTS.indexOf(String(next.height_max || ""));
        if (minIndex >= 0 && maxIndex >= 0 && minIndex > maxIndex) {
          if (key === "height_min") next.height_max = value;
          else next.height_min = value;
        }
      }
      return next;
    });
  };

  const isMultiSelected = (field: string, val: string) => {
    const current = String(filters[field] || "")
      .split(",")
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);
    return current.includes(val.trim().toLowerCase());
  };

  const toggleMulti = (field: string, val: string) => {
    const current = String(filters[field] || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const exists = current.some((x) => x.toLowerCase() === val.toLowerCase());
    let updated: string[];
    if (exists) {
      updated = current.filter((x) => x.toLowerCase() !== val.toLowerCase());
    } else {
      updated = [...current, val];
    }
    setF(field, updated.join(","));
  };

  // Subcastes based on selected castes
  const availableSubcastes = useMemo(() => {
    const selectedCastes = String(filters.caste || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (!selectedCastes.length) return [];
    const subs: string[] = [];
    selectedCastes.forEach((c) => {
      const match = Object.keys(CASTE_SUBCASTES).find((k) => k.toLowerCase() === c.toLowerCase());
      if (match && CASTE_SUBCASTES[match]) {
        subs.push(...CASTE_SUBCASTES[match]);
      }
    });
    return sortUniqueOptions(subs);
  }, [filters.caste]);

  const visibleSubcastes = useMemo(() => {
    const selected = String(filters.sub_caste || "").split(",").map((value) => value.trim()).filter(Boolean);
    return sortUniqueOptions([...availableSubcastes, ...selected]);
  }, [availableSubcastes, filters.sub_caste]);

  // Filtered Castes & Districts in Search List
  // Religion first: the community list follows the religion filter. Showing Muslim
  // and Christian community names to a Hindu family, or Hindu caste names to a
  // Muslim family, is the rule the matching engine already enforces (FLT-04).
  const communityPool = useMemo(
    () => (filters.religion ? (COMMUNITIES_BY_RELIGION[filters.religion] || CASTES) : CASTES),
    [filters.religion],
  );
  // The quick chips are a shortcut into the same list, so a chip the current
  // religion does not carry is not offered at all.
  const quickCastes = useMemo(
    () => ["Reddy", "Kamma", "Kapu", "Brahmin", "Arya Vysya", "Padmashali", "Velama", "Yadav", "Goud"].filter((c) => communityPool.includes(c)),
    [communityPool],
  );

  const filteredCastesList = useMemo(() => {
    if (!casteSearch) return communityPool;
    const q = casteSearch.trim().toLowerCase();
    return communityPool.filter((c) => c.toLowerCase().includes(q) || (CASTE_TELUGU[c] || "").toLowerCase().includes(q));
  }, [casteSearch, communityPool]);

  const filteredDistrictsList = useMemo(() => {
    const base = filters.state ? DISTRICTS_BY_STATE[filters.state] || ALL_DISTRICTS_COMBINED : ALL_DISTRICTS_COMBINED;
    if (!districtSearch) return base;
    const q = districtSearch.trim().toLowerCase();
    return base.filter((d) => d.toLowerCase().includes(q) || (DISTRICT_TELUGU[d] || "").toLowerCase().includes(q));
  }, [filters.state, districtSearch]);

  const filteredEducationsList = useMemo(() => {
    if (!educationSearch) return EDUCATIONS;
    const q = educationSearch.trim().toLowerCase();
    return EDUCATIONS.filter((education) =>
      education.toLowerCase().includes(q) || (EDUCATION_TELUGU[education] || "").toLowerCase().includes(q),
    );
  }, [educationSearch]);

  const selectAllTS = () => {
    setF("state", "TS");
    setF("district", TS_DISTRICTS.join(","));
  };

  const selectAllAP = () => {
    setF("state", "AP");
    setF("district", AP_DISTRICTS.join(","));
  };

  // Active filter tags for chip bar
  const activeChips = (() => {
    const chips: { key: string; label: string; clear: () => void }[] = [];
    if (filters.gender) {
      chips.push({
        key: "gender",
        label: filters.gender === "Bride" ? (te ? "వధువులు" : "Brides") : (te ? "వరులు" : "Grooms"),
        clear: () => setF("gender", ""),
      });
    }
    if (filters.q) {
      chips.push({
        key: "keyword",
        label: `${String(filters.q).trim()}`,
        clear: () => setF("q", ""),
      });
    }
    if (filters.religion) {
      chips.push({
        key: "religion",
        label: `${te ? "మతం" : "Religion"}: ${filters.religion}`,
        clear: () => setF("religion", ""),
      });
    }
    if (filters.caste) {
      String(filters.caste)
        .split(",")
        .forEach((c) => {
          if (c.trim()) {
            chips.push({
              key: `caste_${c}`,
              label: `${te ? (CASTE_TELUGU[c.trim()] || c.trim()) : c.trim()}`,
              clear: () => toggleMulti("caste", c.trim()),
            });
          }
        });
    }
    if (filters.sub_caste) {
      String(filters.sub_caste)
        .split(",")
        .forEach((sc) => {
          if (sc.trim()) {
            chips.push({
              key: `sub_${sc}`,
              label: `${sc.trim()}`,
              clear: () => toggleMulti("sub_caste", sc.trim()),
            });
          }
        });
    }
    if (filters.district) {
      String(filters.district)
        .split(",")
        .forEach((d) => {
          if (d.trim()) {
            chips.push({
              key: `dist_${d}`,
              label: `${te ? (DISTRICT_TELUGU[d.trim()] || d.trim()) : d.trim()}`,
              clear: () => toggleMulti("district", d.trim()),
            });
          }
        });
    }
    if (filters.state) {
      chips.push({
        key: "state",
        label: `${filters.state === "TS" ? "Telangana" : filters.state === "AP" ? "Andhra Pradesh" : "Other"}`,
        clear: () => setF("state", ""),
      });
    }
    if (filters.marital_status) {
      chips.push({
        key: "marital_status",
        label: filters.marital_status,
        clear: () => setF("marital_status", ""),
      });
    }
    if (filters.children) {
      chips.push({
        key: "children",
        label: `${filters.children}`,
        clear: () => setF("children", ""),
      });
    }
    if (filters.education) {
      String(filters.education)
        .split(",")
        .forEach((e) => {
          if (e.trim()) {
            chips.push({
              key: `edu_${e}`,
              label: `${te ? (EDUCATION_TELUGU[e.trim()] || e.trim()) : e.trim()}`,
              clear: () => toggleMulti("education", e.trim()),
            });
          }
        });
    }
    if (filters.job) {
      String(filters.job)
        .split(",")
        .forEach((j) => {
          if (j.trim()) {
            chips.push({
              key: `job_${j}`,
              label: `${j.trim()}`,
              clear: () => toggleMulti("job", j.trim()),
            });
          }
        });
    }
    if (filters.verified_only) {
      chips.push({
        key: "verified",
        label: te ? "ఫోన్ OTP / ఫోటో / ID రివ్యూ రికార్డ్" : "Phone OTP, photo or government ID review recorded",
        clear: () => setF("verified_only", false),
      });
    }
    if (filters.photo_only) {
      chips.push({
        key: "photo",
        label: "With Photo Only",
        clear: () => setF("photo_only", false),
      });
    }
    if (filters.nri_only) {
      chips.push({
        key: "nri",
        label: "NRI Only",
        clear: () => setF("nri_only", false),
      });
    }
    if (filters.age_min > 18 || filters.age_max < 60) {
      chips.push({
        key: "age",
        label: `${filters.age_min} - ${filters.age_max} ${te ? "సం." : "yrs"}`,
        clear: () => {
          setF("age_min", 18);
          setF("age_max", 60);
        },
      });
    }
    if (filters.salary_min > 0) {
      chips.push({
        key: "salary_min",
        label: salaryFloorLabel(Number(filters.salary_min), te),
        clear: () => setF("salary_min", 0),
      });
    }
    if (filters.salary_max > 0) {
      chips.push({
        key: "salary_max",
        label: salaryCeilingLabel(Number(filters.salary_max), te),
        clear: () => setF("salary_max", 0),
      });
    }
    if (filters.height_min || filters.height_max) {
      chips.push({
        key: "height",
        label: `${filters.height_min ? heightLabel(String(filters.height_min)) : (te ? "ఏదైనా" : "Any")} – ${filters.height_max ? heightLabel(String(filters.height_max)) : (te ? "ఏదైనా" : "Any")}`,
        clear: () => { setF("height_min", ""); setF("height_max", ""); },
      });
    }
    const extraChips: [string, boolean, string][] = [
      ["mother_tongue", Boolean(filters.mother_tongue), filters.mother_tongue],
      ["family_type", Boolean(filters.family_type), filters.family_type],
      ["diet", Boolean(filters.diet), dietSummary(filters.diet, te)],
      ["city", Boolean(filters.city), filters.city],
      ["country", Boolean(filters.country), filters.country],
      ["verification_level", Boolean(filters.verification_level), te ? "వెరిఫికేషన్ రికార్డు ఎంపిక" : "Verification record chosen"],
      ["min_completeness", Number(filters.min_completeness) > 0, te ? `ప్రొఫైల్ ${filters.min_completeness}%+` : `Profile ${filters.min_completeness}%+`],
      ["exclude_viewed", Boolean(filters.exclude_viewed), te ? "చూసినవి దాచబడ్డాయి" : "Viewed hidden"],
      ["exclude_interested", Boolean(filters.exclude_interested), te ? "రిక్వెస్ట్ ఉన్నవి దాచబడ్డాయి" : "Requests hidden"],
      ["skip_same_gothram", Boolean(filters.skip_same_gothram), te ? "ఒకే గోత్రం తప్పించు" : "Same gothram skipped"],
    ];
    extraChips.forEach(([key, active, label]) => {
      if (!active) return;
      chips.push({
        key,
        label,
        clear: () => setF(key, typeof DEFAULT_FILTERS[key] === "boolean" ? false : DEFAULT_FILTERS[key]),
      });
    });
    if (filters.rasi) {
      const rasiNames = String(filters.rasi).split(",").map((value) => RASIS.find((item) => item.en.toLowerCase() === value.trim().toLowerCase())?.display || value.trim());
      chips.push({
        key: "rasi",
        label: `${rasiNames.join(", ")}`,
        clear: () => setF("rasi", ""),
      });
    }
    if (filters.star) {
      String(filters.star).split(",").forEach((star) => {
        if (star.trim()) {
          const match = NAKSHATRAS.find((item) => item.en.toLowerCase() === star.trim().toLowerCase());
          chips.push({
            key: `star_${star}`,
            label: `${te && match ? `${match.te} (${match.en})` : star.trim()}`,
            clear: () => toggleMulti("star", star.trim()),
          });
        }
      });
    }
    if (filters.dosham) {
      chips.push({
        key: "dosham",
        label: `${te ? "దోషం" : "Dosham"}: ${filters.dosham}`,
        clear: () => setF("dosham", ""),
      });
    }
    return chips;
  })();

  const hasSearchCriteria = Object.entries(filters).some(([key, value]) => {
    if (key === "age_min" || key === "age_max") return value !== DEFAULT_FILTERS[key];
    if (typeof value === "boolean") return value;
    return value !== "" && value !== null && value !== undefined && value !== 0;
  });

  // Fetch a small first page so mobile does not render a wall of 100 profile cards.
  // Additional pages are requested only when the member asks to continue.
  const fetchMatches = useCallback(async (offset = 0, append = false) => {
    const curId = ++reqId.current;
    matchesAbortRef.current?.abort();
    const controller = new AbortController();
    matchesAbortRef.current = controller;
    const timeoutId = setTimeout(() => controller.abort(), 15_000);
    if (append) {
      setLoadingMore(true);
      setLoadMoreError(false);
    } else {
      setLoading(true);
      setSearchPending(true);
      setLoadingMore(false);
      setLoadMoreError(false);
      setRequestError(false);
      setRequestErrorStatus(0);
      setPersonalFilterNote("");
      setRows([]);
      setTotal(0);
      setNextOffset(0);
    }

    try {
      const q = new URLSearchParams();
      Object.entries(filters).forEach(([k, v]) => {
        if (v !== "" && v !== null && v !== undefined && v !== false && v !== 0) {
          q.set(k, String(v));
        }
      });
      q.set("sort", sort);
      q.set("limit", String(MATCH_PAGE_SIZE));
      q.set("offset", String(offset));

      const r = await fetch(`/api/search?${q.toString()}`, { headers: authHeaders(), signal: controller.signal });
      if (!r.ok) {
        if (curId === reqId.current) setRequestErrorStatus(r.status);
        throw new Error("Failed to fetch matches");
      }
      const raw = await readApiJson(r);
      // Signed-out visitors get a teaser envelope. It has no member fields, so it
      // cannot go through the strict page parser; the page asks them to sign in.
      if (raw && typeof raw === "object" && (raw as Row).signin_required === true) {
        if (curId === reqId.current) {
          setSigninRequired(true);
          setRows([]);
          setTotal(0);
          setNextOffset(0);
          setRequestError(false);
          setLoadMoreError(false);
        }
        return;
      }
      setSigninRequired(false);
      const data = readMatchPage(raw, offset, MATCH_PAGE_SIZE);
      if (curId === reqId.current) {
        if (!append) setPersonalFilterNote(data.personalFilterNote);
        setRows((previous) => append ? mergeMatchPages(previous, data.rows) : data.rows);
        setTotal(data.total);
        setNextOffset(data.nextOffset);
      }
    } catch {
      if (curId === reqId.current) {
        if (append) {
          setLoadMoreError(true);
        } else {
          // Never substitute invented/demo profiles for real search results.
          setRows([]);
          setTotal(0);
          setNextOffset(0);
          setRequestError(true);
          setRequestErrorStatus((status) => status || 0);
        }
      }
    } finally {
      clearTimeout(timeoutId);
      if (curId === reqId.current) {
        if (!append) {
          setLoading(false);
          setSearchPending(false);
        }
        setLoadingMore(false);
        if (matchesAbortRef.current === controller) matchesAbortRef.current = null;
      }
    }
  }, [filters, sort]);

  useEffect(() => {
    // Nothing is searched until the session is known. A signed-out visitor gets
    // the gate straight away instead of a request whose only answer can be
    // "sign in", and a signed-in member's first search is not fired from a
    // state that still thinks they are logged out (MT-01, STA-04).
    if (!sessionReady) return;
    if (!sessionAuthenticated) {
      setSigninRequired(true);
      setRows([]);
      setTotal(0);
      setNextOffset(0);
      setRequestError(false);
      setLoadMoreError(false);
      setLoading(false);
      setSearchPending(false);
      return;
    }
    setSearchPending(true);
    setLoadingMore(false);
    setLoadMoreError(false);
    // STA-02 decision, recorded so it is not re-opened: this page has no Search
    // button. Changing a filter starts the search itself, and progress is reported
    // by the live heading, the skeleton cards and aria-busy on the results column,
    // while every filter control stays usable. A button would add a tap for a
    // search the member has already asked for by changing a filter.
    const t = setTimeout(() => { void fetchMatches(0, false); }, 300);
    return () => {
      clearTimeout(t);
      reqId.current += 1;
      matchesAbortRef.current?.abort();
      matchesAbortRef.current = null;
    };
  }, [fetchMatches, sessionReady, sessionAuthenticated]);

  const changeReligion = (value: string) => {
    setFilters((previous) => {
      const next: Row = { ...previous, religion: value };
      if (value !== "Hindu") {
        next.star = "";
        next.rasi = "";
        next.dosham = "";
      }
      // A community from another religion must not survive the switch: it would
      // filter on a value the new list does not contain and quietly return nothing.
      const pool = value ? (COMMUNITIES_BY_RELIGION[value] || CASTES) : CASTES;
      const selected = String(previous.caste || "").split(",").map((item) => item.trim()).filter(Boolean);
      const kept = selected.filter((item) => pool.includes(item));
      if (kept.length !== selected.length) {
        next.caste = kept.join(",");
        next.sub_caste = "";
      }
      return next;
    });
    if (value !== "Hindu" && mobileFilterTab === "astro") setMobileFilterTab("basic");
  };

  const clearAllFilters = () => {
    setAgeAdjusted(false);
    setHeightAdjusted(false);
    setFilters(DEFAULT_FILTERS);
  };

  // One-tap widening from the empty state: merging the patch is enough,
  // the debounced fetch effect re-runs on the new filter state.
  const applyFilterPatch = (patch: Record<string, string | number | boolean>) => {
    setFilters((previous) => ({ ...previous, ...patch }));
  };

  const beginSaveSearch = () => {
    if (!sessionReady || !myTsapId || !sessionAuthenticated) return;
    setSavedSearchNotice(null);
    saveSearchAttempt.current = null;
    setSaveSearchName(`${te ? "నా వెతుకుడు" : "My search"} ${savedSearches.length + 1}`);
    setSaveSearchDialogOpen(true);
  };

  const saveCurrentSearch = async () => {
    const name = saveSearchName.trim();
    if (!name || name.length < 2) {
      setSavedSearchNotice({ tone: "error", text: te ? "పేరును మినిమమ్ 2 అక్షరాలతో ఎంటర్ చేయండి." : "Enter a search name with at least 2 characters." });
      return;
    }
    if (savedSearches.length >= 20) {
      setSavedSearchNotice({ tone: "error", text: te ? "మాక్స్ 20 saved searches మాత్రమే ఉంచవచ్చు." : "You can keep up to 20 saved searches." });
      return;
    }
    if (!sessionReady || !myTsapId || !sessionAuthenticated) {
      setSavedSearchNotice({ tone: "error", text: te ? "ఈ searchను save చేయడానికి login చేయండి." : "Sign in to save this search." });
      return;
    }

    const signature = JSON.stringify({ name, filters, owner: myTsapId });
    if (saveSearchAttempt.current?.signature !== signature) {
      saveSearchAttempt.current = { signature, key: crypto.randomUUID() };
    }
    setSavingSearch(true);
    setSavedSearchNotice(null);
    try {
      const { ok, data, status, needsLogin, errorTelugu } = await apiFetch<{ success?: boolean; search?: SavedSearchItem }>("/api/saved-searches", {
        method: "POST",
        retries: 0,
        body: {
          tsap_id: myTsapId,
          name,
          filters,
          alert: false,
          request_id: saveSearchAttempt.current.key,
        },
      });
      if (status === 0) {
        setSavedSearchNotice({ tone: "error", text: te ? "Search సేవ్ అయ్యిందో కన్ఫర్మ్ చేయలేకపోయాం. ఇదే పేరుతో, ఇదే filtersతో మళ్లీ ప్రయత్నించడం సురక్షితం." : "Could not confirm the search was saved. Retrying with the same name and filters is safe." });
        return;
      }
      if (!ok || !data?.success || !data.search?.search_id) {
        setSavedSearchNotice({
          tone: "error",
          text: errorTelugu || (needsLogin
            ? (te ? "మళ్లీ login చేసి ప్రయత్నించండి." : "Sign in again and retry.")
            : apiDisplayMessage(data, te, te ? "Searchను save చేయలేకపోయాం." : "Could not save this search.")),
        });
        return;
      }
      setSavedSearches((current) => [data.search!, ...current.filter((item) => item.search_id !== data.search!.search_id)]);
      setSaveSearchDialogOpen(false);
      setSavedSearchPanelOpen(true);
      setSavedSearchNotice({
        tone: "success",
        text: te ? "Search మీ ఖాతా‌లో మాత్రమే save అయ్యింది. Notifications ఆఫ్‌లో ఉన్నాయి." : "Search saved privately to your account. Notifications are off.",
      });
    } catch {
      setSavedSearchNotice({ tone: "error", text: te ? "Searchను save చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "Could not save this search. Please try again." });
    } finally {
      setSavingSearch(false);
    }
  };

  const applySavedSearch = useCallback((savedSearch: SavedSearchItem) => {
    const params = new URLSearchParams();
    Object.entries(savedSearch.filters || {}).forEach(([key, value]) => {
      if (Object.prototype.hasOwnProperty.call(DEFAULT_FILTERS, key) && value !== null && value !== undefined && value !== "") {
        params.set(key, String(value));
      }
    });
    const next = parseMatchFilters(params) as Row;
    if (!hasChildrenRelevantMaritalFilter(next.marital_status)) next.children = "";
    setFilters(next);
    setSort("new");
    setSavedSearchPanelOpen(false);
    setConfirmDeleteSearchId("");
    if (typeof window !== "undefined") {
      const urlParams = new URLSearchParams();
      Object.entries(next).forEach(([key, value]) => {
        if (value === "" || value === null || value === undefined || value === false || value === 0) return;
        if ((key === "age_min" || key === "age_max") && value === DEFAULT_FILTERS[key]) return;
        urlParams.set(key, String(value));
      });
      const query = urlParams.toString();
      window.history.replaceState(null, "", `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`);
    }
  }, []);

  // 🔔 Deep link from a WhatsApp alert or the saved-search workspace:
  // /matches?search=<id> applies that saved search once, then drops the param.
  const [deepLinkApplied, setDeepLinkApplied] = useState("");
  useEffect(() => {
    if (!savedSearchesLoaded || deepLinkApplied) return;
    if (typeof window === "undefined") return;
    const requested = new URLSearchParams(window.location.search).get("search");
    if (!requested) return;
    setDeepLinkApplied(requested);
    const match = savedSearches.find((row) => String(row.search_id) === requested);
    if (match) {
      applySavedSearch(match);
      setSavedSearchNotice({
        tone: "success",
        text: `${te ? "మీ saved search అప్లై అయింది" : "Applied your saved search"}: ${match.name || (te ? "సేవ్ చేసిన వెతుకుడు" : "Saved search")}`,
      });
    } else {
      setSavedSearchNotice({
        tone: "error",
        text: te ? "ఆ saved search ఇక లేదు — మీ saved searches నుంచి ఒకటి ఎంచుకోండి." : "That saved search no longer exists — pick one from your saved searches.",
      });
    }
  }, [savedSearchesLoaded, savedSearches, deepLinkApplied, te, applySavedSearch]);

  // A range can also arrive inverted from the address bar, which no input handler
  // ever sees. Correct it once on load, the same way and with the same notice, so
  // a shared link cannot put the page into a state the form would have refused.
  useEffect(() => {
    const ageMin = Number(filters.age_min), ageMax = Number(filters.age_max);
    if (ageMin > ageMax) {
      setAgeAdjusted(true);
      setFilters((prev) => ({ ...prev, age_min: ageMax, age_max: ageMax }));
      return;
    }
    const salaryMin = Number(filters.salary_min || 0), salaryMax = Number(filters.salary_max || 0);
    if (salaryMin > 0 && salaryMax > 0 && salaryMin > salaryMax) {
      setSalaryAdjusted(true);
      setFilters((prev) => ({ ...prev, salary_min: salaryMax, salary_max: salaryMax }));
      return;
    }
    const heightMin = HEIGHTS.indexOf(String(filters.height_min || ""));
    const heightMax = HEIGHTS.indexOf(String(filters.height_max || ""));
    if (heightMin >= 0 && heightMax >= 0 && heightMin > heightMax) {
      setHeightAdjusted(true);
      setFilters((prev) => ({ ...prev, height_min: filters.height_max, height_max: filters.height_max }));
    }
  }, [filters]);

  // The chosen filters live in the address bar. That makes a range's two bounds
  // visible and shareable (FLT-03), and it is what carries a visitor's filters
  // through sign-in and back (MT-04). replaceState, never pushState: changing a
  // filter is not a navigation and must not stack up the back button.
  useEffect(() => {
    if (typeof window === "undefined" || !urlReady) return;
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value === "" || value === null || value === undefined || value === false || value === 0) return;
      if ((key === "age_min" || key === "age_max") && value === DEFAULT_FILTERS[key]) return;
      params.set(key, String(value));
    });
    if (sort && sort !== "new") params.set("sort", sort);
    // A saved-search deep link is applied once and then dropped; keep it until then.
    const pendingSearch = new URLSearchParams(window.location.search).get("search");
    if (pendingSearch && !deepLinkApplied) params.set("search", pendingSearch);
    const query = params.toString();
    const nextUrl = `${window.location.pathname}${query ? `?${query}` : ""}`;
    if (`${window.location.pathname}${window.location.search}` !== nextUrl) {
      window.history.replaceState(null, "", `${nextUrl}${window.location.hash}`);
    }
    setReturnHref((current) => (current === nextUrl ? current : nextUrl));
  }, [filters, sort, urlReady, deepLinkApplied]);

  const turnOffSavedSearchAlerts = async (savedSearch: SavedSearchItem) => {
    if (!myTsapId || !sessionAuthenticated || !savedSearch.search_id) return;
    setTurningOffAlertId(savedSearch.search_id);
    setSavedSearchNotice(null);
    try {
      const { ok, data, errorTelugu } = await apiFetch<{ alert_enabled?: boolean }>(
        `/api/saved-searches/${encodeURIComponent(myTsapId)}/${encodeURIComponent(savedSearch.search_id)}`,
        { method: "PUT", body: { alert: false } },
      );
      if (!ok || data?.alert_enabled !== false) {
        setSavedSearchNotice({ tone: "error", text: errorTelugu || (te ? "Notifications ఆఫ్ చేయలేకపోయాం." : "Could not turn off notifications.") });
        return;
      }
      setSavedSearches((current) => current.map((item) => item.search_id === savedSearch.search_id ? { ...item, alert: false } : item));
      setSavedSearchNotice({ tone: "success", text: te ? "ఈ searchకు notifications ఆఫ్ చేశారు." : "Notifications are off for this search." });
    } catch {
      setSavedSearchNotice({ tone: "error", text: te ? "Notifications ఆఫ్ చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "Could not turn off notifications. Please retry." });
    } finally {
      setTurningOffAlertId("");
    }
  };

  const deleteSavedSearch = async (savedSearch: SavedSearchItem) => {
    if (!myTsapId || !sessionAuthenticated || !savedSearch.search_id) return;
    if (confirmDeleteSearchId !== savedSearch.search_id) {
      setConfirmDeleteSearchId(savedSearch.search_id);
      return;
    }
    setDeletingSearchId(savedSearch.search_id);
    setSavedSearchNotice(null);
    try {
      const { ok, data, errorTelugu } = await apiFetch<{ success?: boolean }>(
        `/api/saved-searches/${encodeURIComponent(myTsapId)}/${encodeURIComponent(savedSearch.search_id)}`,
        { method: "DELETE", retries: 0 },
      );
      if (!ok || !data?.success) {
        setSavedSearchNotice({ tone: "error", text: errorTelugu || (te ? "Searchను delete చేయలేకపోయాం." : "Could not delete this search.") });
        return;
      }
      setSavedSearches((current) => current.filter((item) => item.search_id !== savedSearch.search_id));
      setConfirmDeleteSearchId("");
      setSavedSearchNotice({ tone: "success", text: te ? "Saved search డిలీట్ అయింది." : "Saved search deleted." });
    } catch {
      setSavedSearchNotice({ tone: "error", text: te ? "Searchను delete చేయలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "Could not delete this search. Please retry." });
    } finally {
      setDeletingSearchId("");
    }
  };

  const toggleSave = async (row: Row) => {
    const id = String(row.tsap_id || "").trim();
    if (!id) return;
    if (!sessionReady || !myTsapId || !sessionAuthenticated) {
      setSaveNotice({
        tone: "error",
        text: te ? "ప్రొఫైల్‌ను షార్ట్‌లిస్ట్‌లో చేర్చడానికి ముందుగా login చేయండి." : "Sign in to add profiles to your shortlist.",
        needsLogin: true,
      });
      return;
    }
    if (!savedLoaded) {
      setSaveNotice({
        tone: "error",
        text: te ? "మీ షార్ట్‌లిస్ట్ ఇంకా రెడీగా లేదు. మళ్లీ ప్రయత్నించండి." : "Your shortlist is still loading. Please retry.",
        canRetry: true,
      });
      return;
    }

    setSavingId(id);
    setSaveNotice(null);
    try {
      const { ok, data, status, needsLogin, errorTelugu } = await apiPost<Row>("/api/save", {
        tsap_id: myTsapId,
        target_id: id,
        saved: !savedIds.includes(id),
      });
      if (status === 0) {
        setSaveNotice({ tone: "error", text: te ? "షార్ట్‌లిస్ట్ మారిందో కన్ఫర్మ్ చేయలేకపోయాం. ఇదే చర్యను మళ్లీ ప్రయత్నించడం సురక్షితం." : "Could not confirm the shortlist update. Retrying the same action is safe." });
        return;
      }
      if (needsLogin) {
        setSaveNotice({
          tone: "error",
          text: te ? "షార్ట్‌లిస్ట్ నవీకరించడానికి మళ్లీ login చేయండి." : "Sign in again to update your shortlist.",
          needsLogin: true,
        });
        return;
      }
      if (!ok || !data?.success || typeof data.saved !== "boolean") {
        setSaveNotice({
          tone: "error",
          text: errorTelugu || apiDisplayMessage(data, te, te ? "షార్ట్‌లిస్ట్ నవీకరించలేకపోయాం." : "Could not update your shortlist."),
        });
        return;
      }

      setSavedIds((previous) => data.saved
        ? (previous.includes(id) ? previous : [...previous, id])
        : previous.filter((savedId) => savedId !== id));
      setSaveNotice({
        tone: "success",
        text: apiDisplayMessage(data, te, te ? "షార్ట్‌లిస్ట్ అప్‌డేట్ అయింది." : "Shortlist updated."),
        showShortlist: true,
      });
    } catch {
      setSaveNotice({
        tone: "error",
        text: te ? "షార్ట్‌లిస్ట్ నవీకరించలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "Could not update your shortlist. Please try again.",
      });
    } finally {
      setSavingId("");
    }
  };

  const shareText = (row: Row) => {
    const details = [
      row.age ? `${row.age} ${te ? "సం." : "years"}` : "",
      displayProfileValue(row.caste),
      displayProfileValue(row.education),
      displayProfileValue(row.job),
      displayProfileValue(row.district),
      row.state ? stateFullName(row.state, te) : "",
      displayProfileValue(row.salary),
    ].filter(Boolean);
    const brand = te ? "మన వివాహ (Mana Vivaha)" : "Mana Vivaha (మన వివాహ)";
    return [
      `${brand} ${te ? "ప్రొఫైల్" : "profile"} — ${firstName(row.full_name)} (${row.tsap_id})`,
      details.join(" • "),
      te ? "సభ్యులు ఇచ్చిన వివరాలు; స్వతంత్రంగా కన్ఫర్మ్ చేయండి." : "Member-submitted details; verify independently.",
      `${te ? "పూర్తి వివరాలు" : "Full details"}: ${SITE_CONFIG.siteUrl}/search/${row.tsap_id}`,
    ].filter(Boolean).join("\n");
  };

  const shareWhatsApp = (row: Row) => window.open(`https://wa.me/?text=${encodeURIComponent(shareText(row))}`, "_blank");

  /* ---------- Profile Card Component ---------- */
  const renderCard = (row: Row) => {
    const profileId = String(row.tsap_id || "");
    const isSaved = savedIds.includes(profileId);
    const isSaving = savingId === profileId;
    const photo = row.photo_url || (Array.isArray(row.photo_urls) && row.photo_urls[0]) || "";
    const caste = te ? (CASTE_TELUGU[row.caste] || row.caste || "") : displayProfileValue(row.caste);
    const subCaste = displayProfileValue(row.sub_caste);
    const education = displayProfileValue(row.education);
    const job = displayProfileValue(row.job);
    const district = te ? (DISTRICT_TELUGU[row.district] || row.district || "") : displayProfileValue(row.district);
    const salary = displayProfileValue(row.salary);
    const maritalStatus = displayMaritalStatus(row.marital_status);
    const children = displayProfileValue(row.children);
    const star = displayProfileValue(row.star);
    const rasi = displayProfileValue(row.rasi);
    // Star and rasi are Hindu-only fields. A row that states another religion is
    // not allowed to show them; a row that states no religion keeps today's
    // behaviour, because the payload cannot prove either way (FLT-05).
    const rowReligion = String(row.religion || "").trim().toLowerCase();
    const showHinduFields = !rowReligion || rowReligion === "hindu";
    // MOB-02: no card text below 12px. The check badge over the photo is icon
    // only, and its label is printed at full size beside the contact row, where
    // a phone reader can actually read it (a title tooltip never opens on touch).
    const check = row.is_verified ? recordedCheckBadge(row, te) : null;

    return (
      <div key={row.tsap_id || row.id} className="matches-profile-card mv-surface mv-surface__body mv-card relative flex flex-col justify-between overflow-hidden !p-0">
        {/* 🏛️ TOP-RIGHT BADGES: state (Telangana/Andhra Pradesh) neatga + 2nd Marriage (only if applicable) */}
        <div className="matches-profile-badges flex flex-wrap items-center gap-2 px-4 pt-4">
          {row.state && <span className="text-xs font-black px-2 py-0.5 rounded-full bg-navy/90 text-white shadow-sm backdrop-blur-sm whitespace-nowrap">
            <Landmark aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{stateLabel(row.state, te)}
          </span>}
          {isSecondMarriage(row.marital_status) && (
            <span className="text-xs font-black px-2 py-0.5 rounded-full bg-rose-600 text-white shadow-sm whitespace-nowrap">
              <><Gem aria-hidden="true" className="mr-1 inline h-3 w-3" />{te ? "2వ వివాహం" : "2nd Marriage"}</>
            </span>
          )}
        </div>
        <div className="p-4 sm:p-5 space-y-3.5">
          <div className="flex items-start gap-3.5">
            {/* Avatar / Photo */}
            <div className="relative shrink-0">
              {photo ? (
                <Image src={photo} alt={firstName(row.full_name)} width={96} height={112} unoptimized className="w-20 h-24 sm:w-24 sm:h-28 rounded-2xl object-cover border border-gold/40 shadow-xs" />
              ) : (
                <div className="w-20 h-24 sm:w-24 sm:h-28 rounded-2xl bg-amber-50/80 border border-gold/40 flex flex-col items-center justify-center text-3xl shadow-inner text-maroon">
                  <UserRound aria-hidden="true" className="h-7 w-7" />
                  <span className="mt-1 px-1 text-center text-xs font-bold leading-tight text-slate-500">{te ? "ఫోటో కనిపించదు" : "Photo not shown"}</span>
                </div>
              )}
              {check && (
                <span aria-label={check.label} className="absolute -bottom-1.5 left-1 rounded-full bg-slate-900/90 px-1.5 py-1 text-white shadow" title={check.title}>
                  {check.icon}
                </span>
              )}
            </div>

            {/* Meta & Badges */}
            {/* 📱💻 FIX: name "miss/cut" avvadam bug — Link ki min-w-0 lekapothe flex truncate
                pani cheyyadu (parent overflow ki compute avvakunda content pedda size teesukuntundi,
                phone lo ID/heart button push ayyi peru kanipinchakunda potundi). Ippudu peru eppudu
                neatga (…) tho truncate avuthundi, ID + heart eppudu kanipistayi (shrink-0). */}
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex items-center justify-between gap-1">
                <Link href={`/search/${row.tsap_id}`} className="min-w-0 flex-1 break-words font-extrabold text-sm sm:text-base text-navy hover:text-maroon flex flex-wrap items-center gap-x-1.5 gap-y-0.5">
                  <span className="break-words">{firstName(row.full_name) || row.tsap_id}</span>
                  <span className="break-all font-mono text-xs font-semibold text-slate-600">({row.tsap_id})</span>
                </Link>

                <button
                  type="button"
                  onClick={() => { void toggleSave(row); }}
                  disabled={!sessionReady || (!!sessionAuthenticated && !savedLoaded) || !!savingId}
                  aria-label={isSaving
                    ? (te ? "ఎంపికల లిస్ట్‌ను మారుస్తున్నాము" : "Updating shortlist")
                    : !sessionReady || (!!sessionAuthenticated && !savedLoaded)
                      ? (te ? "ఎంపికల లిస్ట్ లోడ్ అవుతోంది" : "Loading shortlist status")
                      : !sessionAuthenticated || !myTsapId
                        ? (te ? "ఎంపికల లిస్ట్‌లో చేర్చడానికి ప్రవేశించండి" : "Log in to save this profile")
                        : isSaved
                          ? (te ? "ఎంపికల లిస్ట్ నుండి డిలీట్ చేయండి" : "Remove from shortlist")
                          : (te ? "ఎంపికల లిస్ట్‌లో చేర్చండి" : "Shortlist profile")}
                  aria-pressed={isSaved}
                  aria-busy={isSaving || (!!sessionAuthenticated && !savedLoaded)}
                  title={isSaved ? (te ? "ఎంపికల లిస్ట్ నుండి డిలీట్ చేయండి" : "Remove from shortlist") : (te ? "ఎంపికల లిస్ట్‌లో చేర్చండి" : "Add to shortlist")}
                  className={`inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-full text-lg transition disabled:cursor-wait disabled:opacity-60 ${isSaved ? "bg-rose-50 text-rose-600" : "text-slate-400 hover:bg-rose-50 hover:text-rose-500"}`}
                >
                  {isSaving || (!!sessionAuthenticated && !savedLoaded) ? <LoaderCircle aria-hidden="true" className="h-5 w-5 animate-spin" /> : <Heart aria-hidden="true" className="h-5 w-5" fill={isSaved ? "currentColor" : "none"} />}
                </button>
              </div>

              {(caste || subCaste || row.age || displayProfileValue(row.height)) && (
                <p className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 break-words text-xs font-bold text-maroon">
                  {caste && <span>{caste}</span>}
                  {subCaste && <span className="text-slate-500">({subCaste})</span>}
                  {row.age && <span><Cake aria-hidden="true" className="mr-1 inline h-3 w-3" />{row.age} {te ? "సం." : "years"}</span>}
                  {displayProfileValue(row.height) && <span>{displayProfileValue(row.height)}</span>}
                </p>
              )}
              {(() => {
                // Facts only: each chip restates a filter this member set and
                // the value the profile actually carries. No score, no guess.
                const reasons = matchReasons(row, filters, { limit: 2 });
                if (reasons.length === 0) return null;
                return (
                  <ul className="mt-1 flex flex-wrap gap-1" aria-label={te ? "ఈ ప్రొఫైల్ ఎందుకు కనిపిస్తుంది" : "Why this profile appears"}>
                    {reasons.map((reason) => (
                      <li key={reason.id} className="max-w-full">
                        <span
                          title={te ? reason.te : reason.en}
                          className="inline-flex max-w-full items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs font-bold text-maroon ring-1 ring-gold/40"
                        >
                          <span aria-hidden="true">{reason.icon}</span>
                          <span className="break-words">{te ? reason.te : reason.en}</span>
                        </span>
                      </li>
                    ))}
                  </ul>
                );
              })()}

              {/* 💍 Second Marriage detail (ONLY for genuine 2nd marriage profiles — 1st marriage
                  / Pelli Kaledu / Never Married ki idi ఎప్పుడూ కనిపించదు) */}
              {isSecondMarriage(row.marital_status) && (
                <div className="flex items-center gap-1.5 flex-wrap pt-0.5">
                  <span className="text-xs font-black px-2 py-0.5 rounded-full bg-rose-50 text-rose-800 border border-rose-200">
                    {te ? secondMarriageLabel(row.marital_status, true) : secondMarriageLabel(maritalStatus, false)}
                  </span>
                  {children && children !== "None" && (
                    <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-amber-50 text-amber-900 border border-amber-200">
                      <Baby aria-hidden="true" className="mr-1 inline h-3 w-3" />{children}
                    </span>
                  )}
                </div>
              )}

              {(education || job) && (
                <p className="break-words text-xs font-medium leading-relaxed text-slate-700">
                  {[education, job].filter(Boolean).join(" • ")}
                </p>
              )}

              {(district || row.state || salary) && (
                <p className="break-words text-xs leading-relaxed text-slate-500">
                  {[
                    district ? <span key="d" className="inline-flex items-center gap-1"><MapPin aria-hidden="true" className="h-3 w-3" />{district}</span> : null,
                    row.state ? <span key="s">{stateFullName(row.state, te)}</span> : null,
                    salary ? <span key="m" className="inline-flex items-center gap-1"><IndianRupee aria-hidden="true" className="h-3 w-3" />{salary}</span> : null,
                  ].filter(Boolean).reduce<React.ReactNode[]>((acc, node, i) => (i === 0 ? [node] : [...acc, <span key={`sep-${i}`} aria-hidden="true"> • </span>, node]), [])}
                </p>
              )}
              <div className="flex flex-wrap items-center gap-1.5 break-words pt-0.5 font-mono text-xs text-slate-500">
                <span><Lock aria-hidden="true" className="mr-1 inline h-3 w-3" />{te ? "నంబర్:" : "Contact:"}</span>
                <span className="rounded-lg bg-slate-100 px-2 py-0.5 font-bold text-slate-700">{row.phone_masked || (te ? "గోప్యంగా ఉంచాం" : "Hidden for privacy")}</span>
                {check && (
                  <span className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2 py-0.5 font-sans font-bold text-slate-700" title={check.title}>
                    {check.icon}{check.label}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Optional profile details: factual only, never a compatibility percentage */}
          <div className="border-t border-slate-100 pt-2 text-xs">
            <div className="flex flex-wrap items-center gap-1.5">
              {showHinduFields && star && <span className="rounded-full border border-amber-300 bg-amber-100 px-2.5 py-0.5 text-xs font-bold text-amber-900"><Star aria-hidden="true" className="mr-1 inline h-3 w-3" />{star}</span>}
              {showHinduFields && rasi && <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">{rasi}</span>}
            </div>
            {Array.isArray(row.observations) && row.observations.length > 0 ? (
              <div className="mt-2">
                <p className="text-xs font-bold text-slate-500">{te ? "రెండు profiles లో ఎంటర్ చేసిన వివరాలు (స్వతంత్రంగా కన్ఫర్మ్ చేయండి)" : "Details listed by both profiles (verify independently)"}</p>
                <ul className="mt-1 space-y-1 text-xs leading-5 text-slate-600">
                  {row.observations.slice(0, 3).map((item: string, i: number) => <li key={i}>• {te ? ((Array.isArray(row.observations_te) && row.observations_te[i]) || item) : apiDisplayMessage({ message_en: item }, false, "This detail is not available in English.")}</li>)}
                </ul>
              </div>
            ) : null}
            {Array.isArray(row.preference_checks) && row.preference_checks.length > 0 ? (
              <div className="mt-2 rounded-lg bg-slate-50 p-2">
                <p className="text-xs font-bold text-slate-500">{te ? "మీరు సేవ్ చేసిన preference checks (compatibility verdict కాదు)" : "Your saved preference checks (not a compatibility verdict)"}</p>
                <ul className="mt-1 space-y-1 text-xs leading-5 text-slate-600">
                  {row.preference_checks.slice(0, 2).map((item: any, i: number) => <li key={`${item.key}-${i}`}>• {te ? (item.note_te || item.note) : apiDisplayMessage({ message_en: item.note_en, message: item.note }, false, "Saved preference details are not available in English.")}</li>)}
                </ul>
              </div>
            ) : null}
          </div>
        </div>

        {/* Action Buttons — a 2×2 grid on phones so every target is ≥44px and
            the Telugu labels never have to wrap inside a squeezed button. */}
        <div className="grid grid-cols-2 gap-2 border-t border-slate-100 bg-slate-50 p-3">
          <Link
            href={`/search/${row.tsap_id}`}
            className="mv-btn mv-btn--secondary min-h-11"
          >
            <Eye aria-hidden="true" className="h-4 w-4 shrink-0" /><span>{te ? "వివరాలు" : "View profile"}</span>
          </Link>

          <Link
            href={`/biodata?id=${row.tsap_id}`}
            className="mv-btn min-h-11 border-amber-300 bg-amber-50 text-maroon hover:bg-amber-100"
            title={te ? "HD కలర్ బయోడేటా డౌన్‌లోడ్" : "Download a high-resolution biodata card"}
          >
            <FileText aria-hidden="true" className="h-4 w-4 shrink-0" /><span>{te ? "బయోడేటా" : "Biodata"}</span>
          </Link>

          <button type="button"
            onClick={() => setUnlockTarget(row)}
            className="mv-btn mv-btn--contact min-h-11"
          >
            <Phone aria-hidden="true" className="h-4 w-4 shrink-0" /><span>{te ? "సంప్రదింపు చేయండి" : "Contact"}</span>
          </button>

          <button type="button"
            onClick={() => setProposalTarget(row)}
            className="mv-btn mv-btn--wa min-h-11"
            aria-label={te ? "వాట్సాప్‌లో పంచుకోండి, సంబంధం వివరాలు" : "Share on WhatsApp, profile details"}
            title={te ? "WhatsApp లో సంబంధం వివరాలు షేర్ చేయండి" : "Share profile details on WhatsApp"}
          >
            <WhatsAppIcon className="h-4 w-4 shrink-0" mono />
            <span>{te ? "వాట్సాప్‌లో పంచుకోండి" : "Share on WhatsApp"}</span>
          </button>
        </div>
      </div>
    );
  };

  // Two first-frame states. The session is resolved in the browser, so the first
  // frame cannot know which one is right: both are rendered and CSS shows
  // exactly one (see workspace.css and the hint script in page.tsx). A member
  // must never see the sign-in card, and a visitor must never wait on a request
  // to be told to sign in (MT-01, STA-04).
  const skeletonCards = (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      {[1, 2, 3, 4].map((i) => (
        <div key={i} className="bg-white rounded-3xl border border-gold/20 p-5 space-y-4 animate-pulse">
          <div className="flex gap-4">
            <div className="w-20 h-24 bg-slate-200 rounded-2xl" />
            <div className="flex-1 space-y-2">
              <div className="h-4 bg-slate-200 rounded w-3/4" />
              <div className="h-3 bg-slate-200 rounded w-1/2" />
              <div className="h-3 bg-slate-200 rounded w-5/6" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );

  // MT-06 (candidate B, decided 2026-12-16): for a signed-out visitor the gate IS
  // the hero. It is the same SceneStage the page already renders, so it carries
  // the hero's imagery, frame, palette and typography rather than a lookalike,
  // and the page's own H1 sits inside it where the hero's line sat. The three
  // ticks say what an account gets; Register is the filled action and Login is
  // the quiet one beside it.
  const gateCard = (
    <SceneStage
      base="hindu-4"
      step="01"
      eyebrow={te ? "మన వివాహ · సంబంధాలు" : "MANA VIVAHA · MATCHES"}
      title={te ? "మీకు నచ్చే పరిచయం." : "A thoughtful introduction."}
      compact
      lead={te
        ? "తెలుగు వివాహ వేదిక. ప్రతి ప్రొఫైల్ సభ్యుడు తామే ఇచ్చిన వివరాలతో ఉంటుంది."
        : "A Telugu matrimony platform. Every profile is built from details the member entered."}
      actions={
        <>
          <Link
            href="/register"
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-full bg-[#F2C14E] px-6 py-2.5 text-sm font-black text-[#5C0822] shadow-lg transition hover:brightness-105"
          >
            {te ? "ఉచితంగా రిజిస్టర్ చేసుకోండి" : "Register free"}
          </Link>
          <Link
            href={`/login?next=${encodeURIComponent(returnHref)}`}
            className="inline-flex min-h-11 items-center justify-center gap-2 rounded-full border border-white/40 px-5 py-2.5 text-sm font-bold text-white/90 transition hover:bg-white/10"
          >
            <LogIn aria-hidden="true" className="h-4 w-4" />
            {te ? "లాగిన్" : "Sign in"}
          </Link>
        </>
      }
    >
      <ul className="space-y-1 text-sm font-semibold">
        <li className="flex items-start gap-2"><span aria-hidden="true" className="text-[#F2C14E]">✓</span><span>{te ? "మీ ఫిల్టర్లకు సరిపోయే ప్రొఫైల్స్ చూడటం." : "See the profiles that match your filters."}</span></li>
        <li className="flex items-start gap-2"><span aria-hidden="true" className="text-[#F2C14E]">✓</span><span>{te ? "వెతుకుడును సేవ్ చేసి, ఒక్క నొక్కుతో మళ్లీ తెరవడం." : "Save a search and open it again in one tap."}</span></li>
        <li className="flex items-start gap-2"><span aria-hidden="true" className="text-[#F2C14E]">✓</span><span>{te ? "ఇప్పటికే చూసిన ప్రొఫైల్స్ దాచడం." : "Hide the profiles you have already seen."}</span></li>
      </ul>
    </SceneStage>
  );

  const signInGate = (
    <div role="status" className="mv-surface mv-surface__body space-y-3 text-center">
      <div className="text-maroon"><Lock aria-hidden="true" className="mx-auto h-9 w-9" /></div>
      <h3 className="text-base font-black text-slate-900">{te ? "పూర్తి ప్రొఫైల్స్ సభ్యులకే" : "Full profiles are for signed-in members"}</h3>
      <p className="text-xs text-slate-600">
        {te
          ? "పేరు, కులం, విద్య, ఉద్యోగం, కుటుంబ వివరాలు చూడాలంటే లాగిన్ అవ్వండి. రిజిస్టర్ ఉచితం, మొదటి 3 రిక్వెస్ట్‌లు కూడా ఉచితం."
          : "Sign in to see name, caste, education, occupation and family details. Registering is free, and so are your first three interest requests."}
      </p>
      {/* A wall with no reason loses the visitor: say what signing in actually opens. */}
      <ul className="mx-auto max-w-sm space-y-1.5 text-left text-xs font-semibold text-slate-700">
        <li className="flex items-start gap-1.5"><span aria-hidden="true">✓</span><span>{te ? "మీ ఫిల్టర్లకు సరిపోయే సభ్యుల ప్రొఫైల్స్‌ను చూడవచ్చు." : "See the profiles that match your filters."}</span></li>
        <li className="flex items-start gap-1.5"><span aria-hidden="true">✓</span><span>{te ? "మీ వెతుకుడును సేవ్ చేసుకోవచ్చు, తర్వాత ఒక్క నొక్కుతో మళ్లీ తెరవవచ్చు." : "Save a search and open it again later."}</span></li>
        <li className="flex items-start gap-1.5"><span aria-hidden="true">✓</span><span>{te ? "మీరు ఇప్పటికే చూసిన ప్రొఫైల్స్‌ను దాచవచ్చు." : "Hide the profiles you have already seen."}</span></li>
      </ul>
      <div className="flex flex-wrap justify-center gap-2">
        <Link href={`/login?next=${encodeURIComponent(returnHref)}`} className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-[#7A0C2E] px-4 py-2.5 text-sm font-bold text-white">
          <LogIn aria-hidden="true" className="h-4 w-4" />
          {te ? "లాగిన్" : "Sign in"}
        </Link>
        <Link href="/register" className="inline-flex min-h-11 items-center gap-1.5 rounded-xl border border-[#7A0C2E] px-4 py-2.5 text-sm font-bold text-[#7A0C2E]">
          {te ? "ఉచిత రిజిస్టర్" : "Register free"}
        </Link>
      </div>
    </div>
  );

  return (
    <div className="mv-matches-workspace min-h-dvh bg-[#FAF7F2] pb-24 sm:pb-28">
      <Tilt3D />
      <div className="matches-intro max-w-7xl mx-auto px-4 pt-4">
        {/* One of these two paints, decided by the same first-frame hint the
            results area uses: a member keeps the hero, a visitor gets the offer
            card, and neither waits on a request to find out which. */}
        <div className="mv-pending-first-frame">
          <SceneStage
            base="hindu-4"
            step="01"
            eyebrow={te ? "మన వివాహ · సంబంధాలు" : "MANA VIVAHA · MATCHES"}
            title={te ? "మీకు నచ్చే పరిచయం." : "A thoughtful introduction."}
            lead={te ? "వివరాలు చూడండి. మీకు ముఖ్యమైన వాటితో వెతకండి." : "Explore profiles. Filter by what matters to you."}
          />
        </div>
        {/* Two headings ship in the served HTML on purpose: the route is served
            once and the hint script picks the frame before paint, so both blocks
            have to be there. The unused one is display:none (workspace.css), which
            takes it out of the accessibility tree and paints nothing, so there is
            only ever one heading for a reader or a crawler. Do not switch this to
            visibility, opacity or an offscreen offset: those leave it in the tree. */}
        <div className="mv-gate-first-frame">{gateCard}</div>
      </div>
      {fitPanelEnabled(process.env.NEXT_PUBLIC_MATCH_FIT_UI_ENABLED) ? (
        <div className="max-w-7xl mx-auto px-4 pt-4"><FitMatchesPanel /></div>
      ) : null}
      <div className="max-w-7xl mx-auto px-4 py-3 sm:py-6">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* ================= DESKTOP FILTER SIDEBAR (4 cols) ================= */}
          {/* Held back until the session probe answers: this block is the bulk of the
              document, and it is useless to a visitor whose session is still unknown (WT-01). */}
          {showFilterUI && (
          <div style={{ overflowY: "auto" }} className="mv-surface mv-surface__body sticky top-20 hidden max-h-[calc(100vh-100px)] space-y-4 overflow-y-auto scrollbar-thin lg:col-span-4 lg:block">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="font-black text-sm text-slate-900 flex items-center gap-1.5">
                <span><SlidersHorizontal aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" /></span>
                <span>{te ? "అధునాతన ఫిల్టర్లు" : "Filters"}</span>
                {activeChips.length > 0 && (
                  <span className="bg-maroon text-white text-[11px] font-bold px-2 py-0.5 rounded-full">
                    {activeChips.length}
                  </span>
                )}
              </div>
              {activeChips.length > 0 && (
                <button type="button" onClick={clearAllFilters} className="text-xs font-bold text-rose-600 hover:underline">
                  {te ? "రీసెట్" : "Reset all"}
                </button>
              )}
            </div>

            {/* Children Filter */}
            {hasChildrenRelevantMaritalFilter(filters.marital_status) && (
              <div className="border-t border-slate-100 pt-3 space-y-1.5">
                <label className="text-xs font-black text-slate-800"><Baby aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "పిల్లలు" : "Children"}:</label>
                <select aria-label={te ? "పిల్లలు" : "Children"}
                  value={filters.children || ""}
                  onChange={(e) => setF("children", e.target.value)}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs font-bold"
                >
                  {CHILDREN_FILTER_OPTIONS.map((option) => (
                    <option key={option.value || "all"} value={option.value}>{te ? option.te : option.en}</option>
                  ))}
                </select>
              </div>
            )}

            {/* Keyword Search */}
            <div>
              <label className="block text-xs font-black text-slate-800 mb-1"><Search aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "పేరు / ఐడీ / కీవర్డ్" : "Name / ID / keyword"}:</label>
              <input aria-label={te ? "వెతకండి: ప్రొఫైల్ ID, పేరు, కులం, ఊరు, ఉద్యోగం" : "Search: profile ID, name, community, place, job"}
                type="text"
                placeholder={te ? "ప్రొఫైల్ ID, పేరు, కులం, ఊరు, ఉద్యోగం..." : "Profile ID, name, community, place, job..."}
                value={filters.q}
                onChange={(e) => setF("q", e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-maroon/20 focus:border-maroon"
              />
            </div>

            {/* Gender Toggle */}
            <div className="border-t border-slate-100 pt-3">
              {/* The chips are one group with one visible name, so the group carries the name:
                  two chips reading "All" in two groups that have no accessible name are two
                  identical names to a screen reader (tests/matches-button-names.spec.ts). */}
              <label id="mv-gender-chips-label" className="block text-xs font-black text-slate-800 mb-1.5">{te ? "వధువు / వరుడు" : "Gender"}:</label>
              <div role="group" aria-labelledby="mv-gender-chips-label" className="grid grid-cols-3 gap-1.5">
                {[
                  { v: "", l: te ? "అన్నీ" : "All" },
                  { v: "Bride", l: te ? "వధువు" : "Bride" },
                  { v: "Groom", l: te ? "వరుడు" : "Groom" },
                ].map((g) => (
                  <button type="button"
                    key={g.v}
                    onClick={() => setF("gender", g.v)}
                    className={`min-h-11 rounded-xl border py-1.5 text-center text-xs font-bold transition ${
                      filters.gender === g.v ? "bg-maroon text-white border-maroon shadow-xs" : "bg-slate-50 text-slate-700 border-slate-200 hover:border-maroon/30"
                    }`}
                  >
                    {g.l}
                  </button>
                ))}
              </div>
            </div>

            <div className="border-t border-slate-100 pt-3 space-y-1">
              <label htmlFor="desktop-religion-filter" className="block text-xs font-black text-slate-800">{te ? "మతం" : "Religion"}</label>
              <select
                id="desktop-religion-filter"
                value={filters.religion || ""}
                onChange={(e) => changeReligion(e.target.value)}
                className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm"
              >
                <option value="">{te ? "అన్ని మతాలు" : "All religions"}</option>
                {RELIGIONS.map((religion) => <option key={religion} value={religion}>{religion}</option>)}
              </select>
            </div>

            {/* Caste Multi-Select with Search */}
            <div className="border-t border-slate-100 pt-3 space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-black text-slate-800">{te ? "కులం" : "Caste"}:</label>
                {filters.caste && (
                  <button type="button" onClick={() => setF("caste", "")} className="text-[11px] text-maroon font-bold">
                    {te ? "క్లియర్" : "Clear"}
                  </button>
                )}
              </div>

              {/* Caste Quick Filters */}
              {quickCastes.length > 0 && <div className="flex flex-wrap gap-1">
                {quickCastes.map((c) => {
                  const on = isMultiSelected("caste", c);
                  return (
                    <button
                      key={c}
                      type="button"
                      onClick={() => toggleMulti("caste", c)}
                      className={`min-h-11 rounded-lg border px-2.5 text-[10.5px] font-bold transition ${
                        on ? "bg-maroon text-white border-maroon" : "bg-amber-50/70 border-gold/40 text-maroon hover:bg-gold/20"
                      }`}
                    >
                      {te ? (CASTE_TELUGU[c] || c) : c}
                    </button>
                  );
                })}
              </div>}

              <input aria-label={te ? "కులం వెతకండి..." : "Search communities..."}
                type="text"
                placeholder={te ? "కులం వెతకండి..." : "Search communities..."}
                value={casteSearch}
                onChange={(e) => setCasteSearch(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-maroon"
              />

              <div className="max-h-40 overflow-y-auto space-y-1 pr-1 scrollbar-thin">
                {filteredCastesList.map((c) => {
                  const checked = isMultiSelected("caste", c);
                  return (
                    <label
                      key={c}
                      className={`flex items-center justify-between gap-2 p-1.5 rounded-xl text-xs cursor-pointer transition ${
                        checked ? "bg-amber-50 text-maroon font-black" : "text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        <input type="checkbox" checked={checked} onChange={() => toggleMulti("caste", c)} className="accent-[#7A0C2E] rounded" />
                        <span className="font-bold text-maroon telugu">{te ? (CASTE_TELUGU[c] || c) : c}</span>
                      </div>
                      {englishBracket(te ? (CASTE_TELUGU[c] || c) : c, c, te, Boolean(CASTE_TELUGU[c])) && <span className="text-[11px] text-slate-500 font-medium">{englishBracket(te ? (CASTE_TELUGU[c] || c) : c, c, te, Boolean(CASTE_TELUGU[c]))}</span>}
                    </label>
                  );
                })}
              </div>

              {/* Subcastes */}
              {availableSubcastes.length > 0 && (
                <div className="bg-amber-50/70 p-2.5 rounded-2xl border border-gold/30">
                  <label className="block text-[11px] font-black text-maroon mb-1">{te ? "ఉపకులాలు" : "Sub-castes"}:</label>
                  <div className="max-h-28 overflow-y-auto space-y-1 pr-1">
                    {availableSubcastes.map((sc) => {
                      const checked = isMultiSelected("sub_caste", sc);
                      return (
                        <label key={sc} className="flex items-center gap-1.5 text-[11px] cursor-pointer text-slate-800">
                          <input type="checkbox" checked={checked} onChange={() => toggleMulti("sub_caste", sc)} className="accent-[#7A0C2E] rounded" />
                          <span>{sc}</span>
                        </label>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>

            {/* District Multi-Select */}
            <div className="border-t border-slate-100 pt-3 space-y-2">
              <div className="flex items-center justify-between">
                <label id="mv-place-chips-label" className="text-xs font-black text-slate-800"><MapPin aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "స్థలం" : "Place"}:</label>
                {filters.district && (
                  <button type="button" onClick={() => setF("district", "")} className="text-[11px] text-maroon font-bold">
                    {te ? "క్లియర్" : "Clear"}
                  </button>
                )}
              </div>

              {/* State switch. Named by the Place label above it for the same reason as the
                  gender chips: its "All" would otherwise be the second unnamed "All". */}
              <div role="group" aria-labelledby="mv-place-chips-label" className="flex gap-1">
                {[
                  { v: "", l: te ? "అన్నీ" : "All" },
                  { v: "TS", l: `TS (${TS_DISTRICTS.length})` },
                  { v: "AP", l: `AP (${AP_DISTRICTS.length})` },
                ].map((st) => (
                  <button type="button"
                    key={st.v}
                    onClick={() => setF("state", st.v)}
                    className={`flex min-h-11 flex-1 items-center justify-center rounded-lg border text-center text-[10.5px] font-bold transition ${
                      filters.state === st.v ? "bg-maroon text-white border-maroon" : "bg-slate-50 text-slate-700 border-slate-200"
                    }`}
                  >
                    {st.l}
                  </button>
                ))}
              </div>

              <div className="flex items-center justify-between text-[11px]">
                <button type="button" onClick={filters.state === "AP" ? selectAllAP : selectAllTS} className="inline-flex min-h-11 items-center text-[#7A0C2E] font-bold hover:underline">
                  {filters.state === "AP"
                    ? `✓ ${te ? "అన్ని" : "All"} ${AP_DISTRICTS.length} AP ${te ? "జిల్లాలు" : "districts"}`
                    : `✓ ${te ? "అన్ని" : "All"} ${TS_DISTRICTS.length} TS ${te ? "జిల్లాలు" : "districts"}`}
                </button>
              </div>

              <input aria-label={te ? "జిల్లా వెతకండి..." : "Search districts..."}
                type="text"
                placeholder={te ? "జిల్లా వెతకండి..." : "Search districts..."}
                value={districtSearch}
                onChange={(e) => setDistrictSearch(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-2.5 py-1.5 text-xs focus:outline-none focus:ring-1 focus:ring-maroon"
              />

              <div className="max-h-40 overflow-y-auto space-y-1 pr-1 scrollbar-thin">
                {filteredDistrictsList.map((d) => {
                  const checked = isMultiSelected("district", d);
                  return (
                    <label
                      key={d}
                      className={`flex items-center justify-between gap-2 p-1.5 rounded-xl text-xs cursor-pointer transition ${
                        checked ? "bg-amber-50 text-maroon font-black" : "text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center gap-2">
                        <input type="checkbox" checked={checked} onChange={() => toggleMulti("district", d)} className="accent-[#7A0C2E] rounded" />
                        <span className="font-bold text-slate-800 telugu">{te ? (DISTRICT_TELUGU[d] || d) : d}</span>
                      </div>
                      {englishBracket(te ? (DISTRICT_TELUGU[d] || d) : d, d, te, Boolean(DISTRICT_TELUGU[d])) && <span className="text-[11px] text-slate-500 font-medium">{englishBracket(te ? (DISTRICT_TELUGU[d] || d) : d, d, te, Boolean(DISTRICT_TELUGU[d]))}</span>}
                    </label>
                  );
                })}
              </div>
            </div>

            <div className="border-t border-slate-100 pt-3 space-y-3">
              <h3 className="text-xs font-black text-slate-800"><Briefcase aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "ఉద్యోగం & విద్య" : "Career & education"}</h3>
              <div className="max-h-32 overflow-y-auto space-y-1">
                {(isGroomGender(filters.gender) ? ["Not Working / Student", ...WORK_TYPES] : ["Housewife / Homemaker (గృహిణి)", "Not Working / Student", ...WORK_TYPES]).map((workType) => {
                  const checked = isMultiSelected("job", workType);
                  return (
                    <label key={workType} className="flex min-h-11 items-center gap-2 rounded-lg px-2 text-xs hover:bg-slate-50 cursor-pointer">
                      <input type="checkbox" checked={checked} onChange={() => toggleMulti("job", workType)} className="accent-[#7A0C2E] rounded" />
                      <span>{workType === "Housewife / Homemaker (గృహిణి)" ? (te ? "గృహిణి" : "Housewife / homemaker") : workType}</span>
                    </label>
                  );
                })}
              </div>
              <input aria-label={te ? "ఎడ్యుకేషన్‌ను వెతకండి..." : "Search education..."}
                type="search"
                value={educationSearch}
                onChange={(e) => setEducationSearch(e.target.value)}
                placeholder={te ? "ఎడ్యుకేషన్‌ను వెతకండి..." : "Search education..."}
                className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm"
              />
              <div className="max-h-32 overflow-y-auto space-y-1">
                {filteredEducationsList.map((education) => {
                  const checked = isMultiSelected("education", education);
                  return (
                    <label key={education} className="flex min-h-11 items-center gap-2 rounded-lg px-2 text-xs hover:bg-slate-50 cursor-pointer">
                      <input type="checkbox" checked={checked} onChange={() => toggleMulti("education", education)} className="accent-[#7A0C2E] rounded" />
                      <span>{te ? (EDUCATION_TELUGU[education] || education) : education}</span>
                    </label>
                  );
                })}
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <label className="block space-y-1 text-[11px] font-bold text-slate-700">
                  <span>{te ? "మినిమమ్ వార్షిక ఇన్‌కమ్" : "Minimum annual income"}</span>
                  <select value={String(filters.salary_min || 0)} onChange={(e) => setRangeFilter("salary_min", Number(e.target.value))} className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-2 text-xs">
                    <option value="0">{te ? "ఏదైనా" : "Any"}</option>
                    {SALARIES_DETAILED.filter((salary) => salary.minLakhs > 0).map((salary) => <option key={salary.id} value={String(Math.round(salary.minLakhs * 100_000))}>{salaryFloorLabel(Math.round(salary.minLakhs * 100_000), te)}</option>)}
                  </select>
                </label>
                <label className="block space-y-1 text-[11px] font-bold text-slate-700">
                  <span>{te ? "మాక్స్ వార్షిక ఇన్‌కమ్" : "Maximum annual income"}</span>
                  <select value={String(filters.salary_max || 0)} onChange={(e) => setRangeFilter("salary_max", Number(e.target.value))} className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-2 text-xs">
                    {SALARY_CEILING_VALUES.map((value) => <option key={value} value={value}>{salaryCeilingLabel(value, te)}</option>)}
                  </select>
                </label>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <label className="block space-y-1 text-[11px] font-bold text-slate-700">
                  <span>{te ? "కనిష్ఠ ఎత్తు" : "Min Height"}</span>
                  <select aria-label={te ? "కనిష్ఠ ఎత్తు" : "Min Height"} value={filters.height_min || ""} onChange={(e) => setRangeFilter("height_min", e.target.value)} className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-2 text-xs">
                    <option value="">{te ? "ఏదైనా" : "Any"}</option>
                    {HEIGHTS.map((height) => <option key={height} value={height}>{heightLabel(height)}</option>)}
                  </select>
                </label>
                <label className="block space-y-1 text-[11px] font-bold text-slate-700">
                  <span>{te ? "గరిష్ఠ ఎత్తు" : "Max Height"}</span>
                  <select aria-label={te ? "గరిష్ఠ ఎత్తు" : "Max Height"} value={filters.height_max || ""} onChange={(e) => setRangeFilter("height_max", e.target.value)} className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-2 text-xs">
                    <option value="">{te ? "ఏదైనా" : "Any"}</option>
                    {HEIGHTS.map((height) => <option key={height} value={height}>{heightLabel(height)}</option>)}
                  </select>
                </label>
                {salaryAdjusted && <p role="status" className="text-xs leading-relaxed text-amber-900 col-span-2">{te ? "కనిష్ఠ జీతం గరిష్ఠ జీతాన్ని మించకూడదు. రెండు పరిమితులను ఎంచుకున్న విలువకు మార్చాం." : "Minimum salary cannot exceed maximum salary. Both limits have been set to the value you chose."}</p>}
                {heightAdjusted && <p role="status" className="text-xs leading-relaxed text-amber-900 col-span-2">{te ? "కనిష్ఠ ఎత్తు Max Heightను మించకూడదు. రెండు పరిమితులను సమానంగా మార్చాం." : "Minimum height cannot exceed maximum height. Both limits have been set to the selected height."}</p>}
              </div>
            </div>

            {hinduSelected && (
            <div className="border-t border-slate-100 pt-3 space-y-3">
              <h3 className="text-xs font-black text-slate-800"><Moon aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "జ్యోతిష్య వివరాలు (ఐచ్ఛికం)" : "Astrology details (optional)"}</h3>
              <label className="block space-y-1 text-xs font-bold text-slate-700">
                <span>{te ? "రాశి" : "Rasi"}</span>
                <select value={filters.rasi || ""} onChange={(e) => setF("rasi", e.target.value)} className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm">
                  <option value="">{te ? "అన్ని రాశులు" : "All rasis"}</option>
                  {RASIS.map((rasi) => <option key={rasi.en} value={rasi.en}>{te ? `${rasi.te} (${rasi.en})` : rasi.display}</option>)}
                </select>
              </label>
              <div className="space-y-1">
                <label className="block text-xs font-bold text-slate-700">{te ? "నక్షత్రం" : "Nakshatra"}</label>
                <div className="max-h-32 overflow-y-auto space-y-1 rounded-xl border border-slate-100 p-2">
                  {NAKSHATRAS.map((star) => (
                    <label key={star.en} className="flex min-h-9 items-center gap-2 text-xs cursor-pointer">
                      <input aria-label={te ? "నక్షత్రం" : "Nakshatra"} type="checkbox" checked={isMultiSelected("star", star.en)} onChange={() => toggleMulti("star", star.en)} className="accent-[#7A0C2E] rounded" />
                      <span>{te ? `${star.te} (${star.en})` : star.en}</span>
                    </label>
                  ))}
                </div>
              </div>
              <label className="block space-y-1 text-xs font-bold text-slate-700">
                <span>{te ? "దోషం (సభ్యుడు ఎంటర్ చేసిన పదం)" : "Dosham (member-entered text)"}</span>
                <input type="text" maxLength={80} value={filters.dosham || ""} onChange={(e) => setF("dosham", e.target.value)} placeholder={te ? "ప్రొఫైల్‌లో ఉన్న పదాన్ని ఎంటర్ చేయండి" : "Enter text shown in a profile"} className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm" />
              </label>
              <p className="rounded-xl bg-amber-50 p-2.5 text-[10px] leading-relaxed text-amber-900">
                {te ? "ఇవి సభ్యులు ఇచ్చిన వివరాలు మాత్రమే; అనుకూలత స్కోరు లేదా ఫలిత సజెషన్ కాదు. తెలియని వివరాలను 'లేదు'గా పరిగణించము." : "Member-provided details only; not a compatibility score or prediction. Unknown details are not treated as 'none'."}
              </p>
            </div>
            )}

            {/* Age Range Slider */}
            <div className="border-t border-slate-100 pt-3 space-y-1.5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-black text-slate-800"><Cake aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "వయస్సు" : "Age"}:</span>
                <span className="font-bold text-maroon">
                  {filters.age_min} - {filters.age_max} {te ? "సం." : "yrs"}
                </span>
              </div>
              {ageControls}
            </div>

            {/* Ecosystem 3.0 Facets: Mother Tongue, Country/NRI, City, Verification Badge */}
            <div className="border-t border-slate-100 pt-3 space-y-2.5 text-xs">
              <div>
                <label className="block font-black text-slate-800 mb-1"><Languages aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "మాతృభాష" : "Mother tongue"}:</label>
                <select
                  aria-label={te ? "మాతృభాష" : "Mother tongue"}
                  value={filters.mother_tongue || ""}
                  onChange={(e) => setF("mother_tongue", e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-bold"
                >
                  <option value="">{te ? "ఏదైనా" : "Any"}</option>
                  <option value="Telugu">{te ? "తెలుగు (Telugu)" : "Telugu"}</option>
                  <option value="Kannada">Kannada</option>
                  <option value="Tamil">Tamil</option>
                  <option value="Hindi">Hindi</option>
                  <option value="Urdu">Urdu</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-black text-slate-800 mb-1"><Globe aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "దేశం" : "Country"}:</label>
                  <input
                    aria-label={te ? "దేశం" : "Country"}
                    value={filters.country || ""}
                    onChange={(e) => setF("country", e.target.value)}
                    placeholder={te ? "భారత్ / USA / UK" : "India / USA / UK"}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-semibold"
                  />
                </div>
                <div>
                  <label className="block font-black text-slate-800 mb-1"><Building2 aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "నగరం" : "City"}:</label>
                  <input
                    aria-label={te ? "నగరం" : "City"}
                    value={filters.city || ""}
                    onChange={(e) => setF("city", e.target.value)}
                    placeholder={te ? "హైదరాబాద్ / వైజాగ్" : "Hyderabad / Vizag"}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-semibold"
                  />
                </div>
              </div>
              <div>
                <label className="block font-black text-slate-800 mb-1"><IdCard aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "వెరిఫికేషన్ స్థాయి" : "Verification badge"}:</label>
                <select
                  aria-label={te ? "వెరిఫికేషన్ స్థాయి" : "Verification badge"}
                  value={filters.verification_level || ""}
                  onChange={(e) => setF("verification_level", e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-bold"
                >
                  <option value="">{te ? "అన్ని ప్రొఫైల్‌లు" : "All profiles"}</option>
                  <option value="phone,photo,id">{te ? "ఫోన్ OTP లేదా అంతకంటే ఎక్కువ రిజిస్టర్ అయినవి" : "Phone OTP or more recorded"}</option>
                  <option value="photo,id">{te ? "ఫోటో రివ్యూ లేదా ID రివ్యూ" : "Photo review or ID review"}</option>
                  <option value="id">{te ? "ID రివ్యూ రికార్డ్ అయినవి" : "ID review recorded"}</option>
                </select>
                <p className="mt-1 text-[11px] font-normal leading-snug text-slate-600">{te ? "ఇది మేము ఎంటర్ చేసిన రివ్యూ మాత్రమే. వ్యక్తి ఐడీ లేదా సెక్యూరిటీకు హామీ కాదు." : "This shows only the review we recorded. It is not a guarantee of identity or safety."}</p>
              </div>
              <div>
                <label className="block font-black text-slate-800 mb-1"><House aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "కుటుంబ రకం" : "Family type"}:</label>
                <select aria-label={te ? "కుటుంబ రకం" : "Family type"} value={filters.family_type || ""} onChange={(e) => setF("family_type", e.target.value)} className="w-full rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-bold">
                  <option value="">{te ? "ఏదైనా" : "Any"}</option>
                  <option value="Nuclear">{te ? "చిన్న కుటుంబం" : "Nuclear"}</option>
                  <option value="Joint">{te ? "ఉమ్మడి కుటుంబం" : "Joint"}</option>
                </select>
              </div>
              <div>
                <label className="block font-black text-slate-800 mb-1">{te ? "ఆహారపు అలవాటు" : "Diet"}:</label>
                <select aria-label={te ? "ఆహారపు అలవాటు" : "Diet"} value={filters.diet || ""} onChange={(e) => setF("diet", e.target.value)} className="w-full rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-bold">
                  <option value="">{te ? "ఏదైనా" : "Any"}</option>
                  <option value="Vegetarian">{te ? "శాఖాహారం" : "Vegetarian"}</option>
                  <option value="Non-Vegetarian">{te ? "మాంసాహారం" : "Non-vegetarian"}</option>
                </select>
                <p className="mt-1 text-[11px] font-normal leading-snug text-slate-600">{te ? "సభ్యులు ఎంటర్ చేసిన వివరం మాత్రమే; తెలియజేయని ప్రొఫైల్‌లు ఎంపికలోకి రావు." : "Member-entered only; profiles that have not shared a diet are not included in a selection."}</p>
              </div>
              <div>
                <label className="block font-black text-slate-800 mb-1"><ClipboardList aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "ప్రొఫైల్ పూర్తి శాతం" : "Profile completeness"}:</label>
                <select aria-label={te ? "ప్రొఫైల్ పూర్తి శాతం" : "Profile completeness"} value={String(filters.min_completeness || 0)} onChange={(e) => setF("min_completeness", Number(e.target.value))} className="w-full rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-bold">
                  <option value="0">{te ? "ఏదైనా" : "Any"}</option>
                  <option value="50">50%+</option>
                  <option value="70">70%+</option>
                  <option value="90">90%+</option>
                </select>
              </div>
              <label className={`flex items-start gap-2 rounded-xl bg-slate-50 p-2.5 font-bold text-slate-800 ${sessionAuthenticated ? "" : "opacity-70"}`}>
                <input type="checkbox" disabled={!sessionAuthenticated} aria-describedby="mv-hide-viewed-reason" checked={Boolean(filters.exclude_viewed)} onChange={(e) => setF("exclude_viewed", e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-[#7A0C2E] disabled:cursor-not-allowed" />
                <span className="min-w-0">{te ? "నేను ఇప్పటికే చూసిన ప్రొఫైల్‌లను దాచండి" : "Hide profiles I have already viewed"}<span id="mv-hide-viewed-reason" className="block text-[11px] font-normal leading-snug text-slate-600">{te ? "సైన్ ఇన్ అయినప్పుడు పనిచేస్తుంది." : "Works when you are signed in."}</span></span>
              </label>
              <label className={`flex items-start gap-2 rounded-xl bg-slate-50 p-2.5 font-bold text-slate-800 ${sessionAuthenticated ? "" : "opacity-70"}`}>
                <input type="checkbox" disabled={!sessionAuthenticated} aria-describedby="mv-hide-requested-reason" checked={Boolean(filters.exclude_interested)} onChange={(e) => setF("exclude_interested", e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-[#7A0C2E] disabled:cursor-not-allowed" />
                <span className="min-w-0">{te ? "నాతో రిక్వెస్ట్ ఉన్న ప్రొఫైల్‌లను దాచండి" : "Hide profiles I have a request with"}<span id="mv-hide-requested-reason" className="block text-[11px] font-normal leading-snug text-slate-600">{te ? "సైన్ ఇన్ అయినప్పుడు పనిచేస్తుంది." : "Works when you are signed in."}</span></span>
              </label>
              <label className="flex items-start gap-2 rounded-xl bg-slate-50 p-2.5 font-bold text-slate-800">
                <input type="checkbox" checked={Boolean(filters.skip_same_gothram)} onChange={(e) => setF("skip_same_gothram", e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-[#7A0C2E]" />
                <span className="min-w-0">{te ? "నా గోత్రంతో సమానమైన ప్రొఫైల్‌లను తప్పించండి" : "Skip profiles with the same gothram as mine"}<span className="block text-[11px] font-normal leading-snug text-slate-600">{te ? "ఐచ్ఛికం. మీ ప్రొఫైల్‌లోని గోత్రం ఆధారంగా. గోత్రం చూపని ప్రొఫైల్‌లు ఫలితాల్లోనే ఉంటాయి; మీది రిజిస్టర్ కాకపోతే ఏదీ దాచబడదు." : "Optional. Uses the gothram in your own profile. Profiles with no gothram shown stay in the results; if yours is not filled in, nothing is hidden."}</span></span>
              </label>
            </div>
          </div>
          )}

          {/* ================= RIGHT COLUMN: MATCHES LIST (8 cols) ================= */}
          <div aria-busy={loading || searchPending} className={showFilterUI ? "lg:col-span-8 space-y-4" : "lg:col-span-12 space-y-4"}>
            {/* Header / Summary Bar */}
            <div className="mv-surface mv-surface__body mv-card flex flex-wrap items-center justify-between gap-2 !p-3 sm:!p-4">
              <div className="order-1">
                <h2 aria-live="polite" aria-atomic="true" className="text-base font-black text-slate-900 sm:text-lg">
                  <Search aria-hidden="true" className="mr-1 inline h-4 w-4" />{sessionPending || signinRequired
                    ? (te ? "సభ్యుల ప్రొఫైల్స్" : "Member profiles")
                    : loading || searchPending
                    ? (te ? "వెతుకుతున్నాము…" : "Searching…")
                    : requestError
                      ? (te ? "ప్రొఫైళ్లను లోడ్ చేయలేకపోయాం" : "Could not load profiles")
                      : rows.length > 0 && rows.length < total
                        ? (te ? `${total} ప్రొఫైల్స్‌లో ${rows.length} చూపిస్తున్నాం` : `Showing ${rows.length} of ${total} matching profiles`)
                        : (te ? `${total} సరిపోలే ప్రొఫైల్స్ లభించాయి` : `${total} matching profiles found`)}
                </h2>
                <p className="text-xs text-slate-500">
                  {filters.verified_only
                    ? (te ? "ఫోన్ OTP, ఫోటో రివ్యూ లేదా గవర్నమెంట్ ID రివ్యూలో మినిమమ్ ఒకటి నమోదు అయింది" : "At least one phone OTP, photo review or government-ID review is recorded")
                    : (te ? "మీ ప్రాధాన్యతలకు సరిపోయే ప్రొఫైల్స్" : "Profiles matching your preferences")}
                </p>
              </div>

              {/* The one text search a phone can reach (main, 2026-12-16). Below the
                  large breakpoint the sidebar that holds the keyword field is hidden,
                  and the filter sheet has tabs, selects and checkboxes but no field to
                  type in, so a member on a phone could narrow by filter but could not
                  search by name, profile ID, community, place or job at all. Same
                  wording, same state and the same URL behaviour as the sidebar field,
                  so a phone search can be shared or bookmarked like any other filter.
                  Hidden at lg and above, where the sidebar field is the one on screen. */}
              <div className="order-2 w-full basis-full lg:hidden">
                <input
                  id="matches-q-mobile"
                  type="search"
                  aria-label={te ? "వెతకండి: ప్రొఫైల్ ID, పేరు, కులం, ఊరు, ఉద్యోగం" : "Search: profile ID, name, community, place, job"}
                  inputMode="search"
                  autoComplete="off"
                  placeholder={te ? "ప్రొఫైల్ ID, పేరు, కులం, ఊరు, ఉద్యోగం..." : "Profile ID, name, community, place, job..."}
                  value={filters.q}
                  onChange={(e) => setF("q", e.target.value)}
                  className="min-h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm focus:border-maroon focus:outline-none focus:ring-2 focus:ring-maroon/20"
                />
              </div>

              <div className="match-results-controls order-3 flex items-center gap-2">
                {/* Mobile Filter Trigger Button */}
                <button type="button"
                  ref={filterTriggerRef}
                  onClick={() => setSheet(true)}
                  aria-haspopup="dialog"
                  aria-expanded={sheet}
                  className="match-results-filter lg:hidden flex min-h-11 items-center gap-1.5 rounded-xl maroon-gradient px-3.5 py-2 text-xs font-bold text-white shadow-sm"
                >
                  <span><SlidersHorizontal aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "ఫిల్టర్లు" : "Filters"}</span>
                  {activeChips.length > 0 && <span className="bg-gold text-maroon px-1.5 rounded-full text-[10px] font-black">{activeChips.length}</span>}
                </button>

                {/* Sort dropdown */}
                <select aria-label={te ? "క్రమబద్ధీకరణ" : "Sort by"}
                  value={sort}
                  onChange={(e) => setSort(e.target.value)}
                  className="min-h-11 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-800 focus:outline-none focus:ring-1 focus:ring-maroon"
                >
                  {SORTS.map((s) => (
                    <option key={s.v} value={s.v}>
                      {te ? s.lTe : s.l}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <CategorizedMatchesBar myTsapId={myTsapId} />

            {saveNotice && (
              <div
                role={saveNotice.tone === "error" ? "alert" : "status"}
                aria-live={saveNotice.tone === "error" ? "assertive" : "polite"}
                className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-sm ${saveNotice.tone === "error" ? "border-amber-200 bg-amber-50 text-amber-950" : "border-emerald-200 bg-emerald-50 text-emerald-950"}`}
              >
                <span className="min-w-0 flex-1">{saveNotice.text}</span>
                <div className="flex flex-wrap items-center gap-2">
                  {saveNotice.needsLogin && (
                    <Link href="/login" className="rounded-lg border border-current px-3 py-1.5 text-xs font-bold underline-offset-2 hover:underline">
                      {te ? "Login" : "Log in"}
                    </Link>
                  )}
                  {saveNotice.showShortlist && (
                    <Link href="/shortlist" className="rounded-lg border border-current px-3 py-1.5 text-xs font-bold underline-offset-2 hover:underline">
                      {te ? "షార్ట్‌లిస్ట్ చూడండి" : "View shortlist"}
                    </Link>
                  )}
                  {saveNotice.canRetry && (
                    <button
                      type="button"
                      onClick={() => { setSaveNotice(null); setSavedLoadAttempt((attempt) => attempt + 1); }}
                      className="rounded-lg border border-current px-3 py-1.5 text-xs font-bold underline-offset-2 hover:underline min-h-11"
                    >
                      {/* It used to say "Retry" / "మళ్లీ ప్రయత్నించండి", the same words as the
                          saved-searches button below and the search-error button beside the
                          results; both alert retries can be on screen at once, so the name is
                          what tells a screen reader user which list failed. The object leads. */}
                      {te ? "Saved searches మళ్లీ లోడ్ చేయండి" : "Reload saved searches"}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => setSaveNotice(null)}
                    aria-label={te ? "సందేశాన్ని క్లోజ్ చేయండి" : "Dismiss message"}
                    className="grid min-h-11 min-w-11 place-items-center rounded-full hover:bg-black/5"
                  >
                    ×
                  </button>
                </div>
              </div>
            )}

            {/* Active Filter Chips Bar */}
            {personalFilterNote && (
              <p role="status" className="rounded-xl bg-amber-50 p-3 text-xs leading-relaxed text-amber-900">
                {personalFilterNote === "sign_in"
                  ? (te ? "గోత్ర ఎంపిక పనిచేయడానికి సైన్ ఇన్ కావాలి. ఇప్పుడు ఏ ప్రొఫైల్ దాచలేదు." : "Sign in to use the same-gothram option. No profile is hidden right now.")
                  : (te ? "మీ ప్రొఫైల్‌లో గోత్రం నమోదు అవ్వలేదు, అందుకే ఏ ప్రొఫైల్ దాచలేదు." : "Your profile has no gothram filled in, so no profile is hidden.")}
              </p>
            )}
            {activeChips.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5">
                {activeChips.map((chip) => (
                  <span
                    key={chip.key}
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-bold bg-amber-50 text-maroon border border-gold/40 shadow-xs"
                  >
                    <span>{chip.label}</span>
                    <button
                      type="button"
                      onClick={chip.clear}
                      aria-label={te ? `${chip.label} ఫిల్టర్ తొలగించండి` : `Remove ${chip.label} filter`}
                      className="ml-1 inline-flex min-h-11 min-w-11 items-center justify-center rounded-full font-bold hover:text-rose-600"
                    >
                      ✕
                    </button>
                  </span>
                ))}
                <button type="button" onClick={clearAllFilters} className="text-xs font-bold text-rose-600 underline ml-2">
                  {te ? "అన్నీ తొలగించు" : "Clear all"}
                </button>
              </div>
            )}

            <p className="matches-privacy text-slate-700"><Lock aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "సంప్రదింపు వివరాలు ఒప్పుకోలు, ప్లాన్ నియమాల ప్రకారమే కనిపిస్తాయి." : "Contact details are shared only under consent and plan rules."}</p>

            {/* Matches Cards Grid */}
            {!loading && !searchPending && !requestError && rows.length > 0 && (
              <details className="matches-explanation text-slate-700"><summary className="cursor-pointer min-h-11 py-2 font-semibold">{te ? "సభ్యులు ఇచ్చిన వివరాలు · స్వయంగా కన్ఫర్మ్ చేసుకోండి" : "Member-submitted details · verify independently"}</summary><p className="rounded-2xl border border-gold/30 bg-white/70 px-3.5 py-2 text-[11px] leading-relaxed text-slate-600">
                <span className="font-bold text-maroon">{te ? "ఎందుకు ఇవి: " : "Why these: "}</span>
                <span className="telugu">{te ? REASON_DISCLAIMER.te : REASON_DISCLAIMER.en}</span>
              </p></details>
            )}
            {sessionPending ? (
              <>
                <div className="mv-pending-first-frame">{skeletonCards}</div>
                <div className="mv-gate-first-frame">{signInGate}</div>
              </>
            ) : signedOut || signinRequired ? (
              /* The offer card is the page's lead now (MT-06); repeating it here
                 would be the same card twice on one screen. What sits here is the
                 count the server computed for these filters (MT-08), streamed in
                 behind a Suspense boundary: the visitor is told that something is
                 behind the door without being told who. It arrives with the rest
                 of the results area, so no second request is made for it, and if
                 it never arrives the area stays empty exactly as it was. */
              signedOutCountSlot ?? null
            ) : loading || searchPending ? (
              skeletonCards
            ) : requestError ? (
              <div role="alert" className="mv-surface mv-surface__body space-y-3 text-center">
                <div className="text-4xl"><Search aria-hidden="true" className="mx-auto h-10 w-10" /></div>
                {/* A region heading, not a second telling of the failure: the page
                    heading above already says the search did not load. */}
                <h3 className="text-base font-black text-slate-900">{te ? "వెతుకుడు ఫలితాలు" : "Search results"}</h3>
                <p className="text-xs text-slate-600">
                  {requestErrorStatus >= 400
                    ? (te ? "ఈసారి సర్వర్ సమాధానం ఇవ్వలేదు. మళ్లీ ప్రయత్నిస్తే సాధారణంగా సరిపోతుంది." : "The server did not answer this time. Trying again usually works.")
                    : (te ? "సమాధానం రాలేదు. కనెక్షన్ తెగిపోయి ఉండవచ్చు." : "No answer came back. The connection may have dropped.")}
                </p>
                <p className="text-xs text-slate-600">{te ? "మీరు పెట్టిన ఫిల్టర్లు అలాగే ఉన్నాయి. మళ్లీ ప్రయత్నించండి." : "Your filters are still set. Try again."}</p>
                {requestErrorStatus >= 400 && (
                  <p className="text-[11px] text-slate-500">
                    {te ? `సహాయానికి ఈ రిఫరెన్స్ చెప్పండి: ${requestErrorStatus}` : `Quote this reference to support: ${requestErrorStatus}`}
                  </p>
                )}
                <button type="button" onClick={() => void fetchMatches()} className="px-5 py-2.5 rounded-xl maroon-gradient text-white text-xs font-bold shadow-md">
                  {te ? "మళ్లీ వెతకండి" : "Search again"}
                </button>
              </div>
            ) : rows.length === 0 ? (
              <div className="mv-surface mv-surface__body space-y-4 text-center sm:!p-8">
                <div className="text-4xl"><Search aria-hidden="true" className="mx-auto h-10 w-10" /></div>
                <h3 className="text-base font-black text-slate-900">{te ? "మీ ఫిల్టర్లకు సరిపోయే ప్రొఫైల్స్ ఇప్పుడు లేవు" : "No profiles match your filters yet"}</h3>
                {activeChips.length > 0 ? (
                  <div className="space-y-2">
                    <p className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                      {te ? `మీరు వాడిన ఫిల్టర్లు (${activeChips.length})` : `Filters you applied (${activeChips.length})`}
                    </p>
                    <ul className="flex flex-wrap justify-center gap-1.5">
                      {activeChips.map((chip) => (
                        <li key={chip.key} className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-semibold text-slate-700">{chip.label}</li>
                      ))}
                    </ul>
                  </div>
                ) : (
                  <p className="text-xs text-slate-600">
                    {te ? "మీరు ఏ ఫిల్టర్ పెట్టలేదు, కాబట్టి ఇది పూర్తి జాబితా: ఇంకా ప్రొఫైల్స్ ఏవీ జాబితాలో లేవు." : "You have no filters set, so this is the whole list: no profiles are listed yet."}
                  </p>
                )}
                <p className="text-xs leading-relaxed text-slate-600">
                  {te ? "మన వివాహ కొత్తది, జాబితా ఇంకా చిన్నది. ప్రొఫైల్స్ రివ్యూ తర్వాతే జాబితాలో కనిపిస్తాయి." : "Mana Vivaha is new, so the list is still small. Profiles appear in the list after review."}
                </p>
                {activeChips.length > 0 && (
                  <p className="text-xs text-slate-600">
                    {te ? "కింది వాటిలో ఒక ఫిల్టర్‌ను సడలించి మళ్లీ ప్రయత్నించండి." : "Relax one filter below and try again."}
                  </p>
                )}
                {(() => {
                  const suggestions = relaxSuggestions(filters, { limit: 3 });
                  if (suggestions.length === 0) return null;
                  return (
                    <div className="space-y-2">
                      <p className="text-[11px] font-bold text-maroon">{te ? "ఒక్క నొక్కుతో సడలించండి" : "One tap to widen"}</p>
                      <div className="flex flex-wrap justify-center gap-2">
                        {suggestions.map((suggestion) => (
                          <button
                            key={suggestion.id}
                            type="button"
                            onClick={() => applyFilterPatch(suggestion.patch)}
                            className="inline-flex min-h-11 items-center gap-1.5 rounded-xl bg-[#7A0C2E] px-4 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-[#5f0a24]"
                          >
                            <span aria-hidden="true">{suggestion.icon}</span>
                            <span>{te ? suggestion.te : suggestion.en}</span>
                            {suggestion.id === "age" && <span className="font-mono">({widenedAgeLabel(filters)})</span>}
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                })()}
                {activeChips.length > 0 && (
                  <button type="button" onClick={clearAllFilters} className="text-xs font-semibold text-slate-600 underline underline-offset-2 transition hover:text-slate-900">
                    {te ? "అన్ని ఫిల్టర్లను రీసెట్ చేయండి" : "Reset all filters"}
                  </button>
                )}
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {rows.map(renderCard)}
              </div>
            )}

            {!loading && !searchPending && !requestError && rows.length > 0 && nextOffset < total && (
              <div className="flex flex-col items-center gap-2 py-2 text-center">
                {loadMoreError && (
                  <p role="alert" className="text-sm text-rose-700">
                    {te ? "మరిన్ని ప్రొఫైల్స్ లోడ్ కాలేదు." : "More profiles could not be loaded."}
                  </p>
                )}
                <button
                  type="button"
                  onClick={() => { void fetchMatches(nextOffset, true); }}
                  disabled={loadingMore}
                  aria-busy={loadingMore}
                  className="min-h-12 min-w-48 rounded-xl border border-maroon/25 bg-white px-5 py-3 text-sm font-bold text-maroon shadow-sm transition hover:bg-rose-50 disabled:cursor-wait disabled:opacity-60"
                >
                  {loadingMore
                    ? (te ? "లోడ్ అవుతోంది…" : "Loading more…")
                    : loadMoreError
                      ? (te ? "మరిన్ని ప్రొఫైల్స్ మళ్లీ లోడ్ చేయండి" : "Retry loading more")
                      : (te ? `మరిన్ని ${Math.min(MATCH_PAGE_SIZE, total - nextOffset)} ప్రొఫైల్స్` : `Load ${Math.min(MATCH_PAGE_SIZE, total - nextOffset)} more profiles`)}
                </button>
              </div>
            )}
            <section aria-label={te ? "వెతుకుడు సాధనాలు" : "Search tools"} className="matches-secondary space-y-4">
      {/* ---------- Sticky Top Quick-Pill Bar ---------- */}
      <details className="matches-quick-tools mv-surface">
          <summary className="min-h-11 cursor-pointer px-4 py-3 font-bold text-maroon"><ChevronRight aria-hidden="true" className="mv-summary-caret mr-1.5 inline h-4 w-4" />{te ? "త్వరిత ఫిల్టర్లు" : "Quick filters"}</summary>
        <div className="max-w-7xl mx-auto px-4 py-2">
          {/* Quick preset rail — one line of pills, scrolls sideways. */}
          <PillScroller label={te ? "త్వరిత ఫిల్టర్లు" : "Quick filters"} fadeFrom="var(--ds-surface)">
            {/* Quick Presets */}
            <button type="button"
              onClick={() => setF("verified_only", !filters.verified_only)}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition flex items-center gap-1.5 border ${
                filters.verified_only ? "bg-emerald-600 text-white border-emerald-600 shadow-xs" : "bg-white text-slate-700 border-slate-200 hover:border-emerald-600"
              }`}
            >
              <span><Crown aria-hidden="true" className="h-6 w-6" /></span>
              <span>{te ? "ఫోన్ OTP / ఫోటో / ID రివ్యూ" : "Phone, photo or government ID check"}</span>
            </button>

            <button type="button"
              onClick={() => setF("photo_only", !filters.photo_only)}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition flex items-center gap-1.5 border ${
                filters.photo_only ? "bg-amber-500 text-white border-amber-500 shadow-xs" : "bg-white text-slate-700 border-slate-200 hover:border-amber-500"
              }`}
            >
              <span><Camera aria-hidden="true" className="h-6 w-6" /></span>
              <span>{te ? "ఫోటో ఉన్నవి" : "With photo"}</span>
            </button>

            <button type="button"
              onClick={applySavedPreferences}
              disabled={!sessionReady || prefLoading}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-black transition flex items-center gap-1.5 ${
                prefApplied
                  ? "bg-emerald-600 text-white shadow-xs"
                  : "bg-gradient-to-r from-amber-500 to-rose-600 text-white shadow-xs hover:brightness-105"
              }`}
            >
              <span><Target aria-hidden="true" className="h-6 w-6" /></span>
              <span>{prefLoading ? (te ? "లోడ్ అవుతోంది…" : "Loading…") : prefApplied ? (te ? "✓ నా ప్రిఫరెన్సెస్ అప్లై అయ్యాయి" : "✓ Preferences applied") : <><Target aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "నా సేవ్ చేసిన ప్రిఫరెన్సెస్" : "Apply saved preferences"}</>}</span>
            </button>

            <button type="button"
              onClick={() => setF("gender", filters.gender === "Bride" ? "" : "Bride")}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition flex items-center gap-1.5 border ${
                filters.gender === "Bride" ? "bg-rose-700 text-white border-rose-700 shadow-xs" : "bg-white text-slate-700 border-slate-200 hover:border-rose-700"
              }`}
            >
              <span><UserRound aria-hidden="true" className="h-6 w-6" /></span>
              <span>{te ? "వధువులు" : "Brides"}</span>
            </button>

            <button type="button"
              onClick={() => setF("gender", filters.gender === "Groom" ? "" : "Groom")}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition flex items-center gap-1.5 border ${
                filters.gender === "Groom" ? "bg-indigo-700 text-white border-indigo-700 shadow-xs" : "bg-white text-slate-700 border-slate-200 hover:border-indigo-700"
              }`}
            >
              <span><UserRound aria-hidden="true" className="h-6 w-6" /></span>
              <span>{te ? "వరులు" : "Grooms"}</span>
            </button>

            <button type="button"
              onClick={() => setF("marital_status", isMaritalFilterOptionSelected(filters.marital_status, "Pelli Kaledu") ? "" : "Pelli Kaledu")}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition border ${
                isMaritalFilterOptionSelected(filters.marital_status, "Pelli Kaledu") ? "bg-maroon text-white border-maroon shadow-xs" : "bg-white text-slate-700 border-slate-200 hover:border-maroon"
              }`}
            >
              {te ? "పెళ్లి కాలేదు" : "Never married"}
            </button>

            <button type="button"
              onClick={() => setF("marital_status", filters.marital_status === "Divorced" ? "" : "Divorced")}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition border ${
                filters.marital_status === "Divorced" ? "bg-rose-700 text-white border-rose-700 shadow-xs" : "bg-white text-slate-700 border-slate-200 hover:border-rose-700"
              }`}
            >
              {te ? "రెండో వివాహం" : "Second marriage"}
            </button>

            {!isGroomGender(filters.gender) && (
              <button type="button"
                onClick={() => toggleMulti("job", "Housewife / Homemaker (గృహిణి)")}
                className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition flex items-center gap-1.5 border ${
                  isMultiSelected("job", "Housewife / Homemaker (గృహిణి)")
                    ? "bg-rose-700 text-white border-rose-700 shadow-xs"
                    : "bg-white text-slate-700 border-slate-200 hover:border-rose-700"
                }`}
              >
                <span><House aria-hidden="true" className="h-6 w-6" /></span>
                <span>{te ? "గృహిణి" : "Homemaker"}</span>
              </button>
            )}

            <button type="button"
              onClick={() => toggleMulti("job", "Software / IT / Tech")}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition border ${
                isMultiSelected("job", "Software / IT / Tech") ? "bg-navy text-white border-navy shadow-xs" : "bg-white text-slate-700 border-slate-200 hover:border-navy"
              }`}
            >
              <Laptop aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />Software / IT
            </button>

            <button type="button"
              onClick={() => toggleMulti("job", "Govt / PSU")}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition border ${
                isMultiSelected("job", "Govt / PSU") ? "bg-maroon text-white border-maroon shadow-xs" : "bg-white text-slate-700 border-slate-200 hover:border-maroon"
              }`}
            >
              <Landmark aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />Govt Jobs
            </button>

            <button type="button"
              onClick={() => setF("state", filters.state === "TS" ? "" : "TS")}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition border ${
                filters.state === "TS" ? "bg-maroon text-white border-maroon shadow-xs" : "bg-white text-slate-700 border-slate-200"
              }`}
            >
              <MapPin aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />Telangana ({TS_DISTRICTS.length})
            </button>

            <button type="button"
              onClick={() => setF("state", filters.state === "AP" ? "" : "AP")}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition border ${
                filters.state === "AP" ? "bg-maroon text-white border-maroon shadow-xs" : "bg-white text-slate-700 border-slate-200"
              }`}
            >
              <Waves aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />Andhra Pradesh ({AP_DISTRICTS.length})
            </button>

            <button type="button"
              onClick={() => setF("nri_only", !filters.nri_only)}
              className={`pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold transition border ${
                filters.nri_only ? "bg-indigo-700 text-white border-indigo-700 shadow-xs" : "bg-white text-slate-700 border-slate-200"
              }`}
            >
              <Globe2 aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />NRI Profiles
            </button>

            {activeChips.length > 0 && (
              <button type="button" onClick={clearAllFilters} className="pill min-h-11 whitespace-nowrap border border-rose-200 bg-rose-50 px-3.5 text-xs font-bold text-rose-600 transition hover:bg-rose-100">
                <X aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? "అన్నీ తీసేయండి" : "Clear all"}
              </button>
            )}
          </PillScroller>
        </div>
      </details>

            <section aria-labelledby="saved-searches-heading" className="mv-surface mv-surface__body sm:!p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0 flex-1 basis-52">
                  <h2 id="saved-searches-heading" className="text-sm font-black text-slate-900"><Bookmark aria-hidden="true" className="mr-1 inline h-4 w-4" />{te ? "సేవ్ చేసిన వెతుకుడులు" : "Saved searches"}</h2>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">
                    {te ? "మీ ఖాతా‌కు మాత్రమే. కొత్త saved searchesకు notifications స్వయంగా ఆన్ కావు." : "Private to your account. Notifications are never enabled for a new saved search."}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {!sessionReady ? (
                    <button type="button" disabled className="min-h-11 rounded-xl border border-slate-200 px-3 text-xs font-bold text-slate-400">
                      {te ? "ఖాతా లోడ్ అవుతోంది…" : "Loading account…"}
                    </button>
                  ) : myTsapId && sessionAuthenticated ? (
                    <button
                      type="button"
                      onClick={beginSaveSearch}
                      disabled={!hasSearchCriteria || savingSearch || savedSearches.length >= 20}
                      title={!hasSearchCriteria ? (te ? "ముందుగా మినిమమ్ ఒక ఫిల్టర్ ఎంచుకోండి" : "Choose at least one filter first") : undefined}
                      className="min-h-11 rounded-xl maroon-gradient px-3.5 text-xs font-bold text-white shadow-sm disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {te ? "ప్రస్తుత వెతుకుడును సేవ్ చేయండి" : "Save current search"}
                    </button>
                  ) : (
                    <Link href="/login?next=%2Fmatches" className="inline-flex min-h-11 items-center rounded-xl border border-maroon/30 px-3.5 text-xs font-bold text-maroon">
                      {te ? "సేవ్ చేయడానికి login" : "Sign in to save"}
                    </Link>
                  )}
                  <button
                    type="button"
                    aria-expanded={savedSearchPanelOpen}
                    aria-controls="saved-search-panel"
                    onClick={() => setSavedSearchPanelOpen((open) => !open)}
                    className="min-h-11 rounded-xl border border-slate-200 bg-slate-50 px-3.5 text-xs font-bold text-slate-800"
                  >
                    {savedSearchPanelOpen ? (te ? "క్లోజ్ చేయండి" : "Hide") : (te ? "నా searches" : "Manage")}
                    {sessionReady && myTsapId && sessionAuthenticated ? ` (${savedSearches.length}/20)` : ""}
                  </button>
                </div>
              </div>

              {savedSearchNotice && (
                <div role={savedSearchNotice.tone === "error" ? "alert" : "status"} aria-live={savedSearchNotice.tone === "error" ? "assertive" : "polite"} className={`mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-xs ${savedSearchNotice.tone === "error" ? "border-amber-200 bg-amber-50 text-amber-950" : "border-emerald-200 bg-emerald-50 text-emerald-950"}`}>
                  <span className="min-w-0 flex-1">{savedSearchNotice.text}</span>
                  {savedSearchNotice.canRetry && (
                    <button type="button" onClick={() => { setSavedSearchNotice(null); setSavedSearchLoadAttempt((attempt) => attempt + 1); }} className="min-h-11 rounded-lg border border-current px-3 font-bold">
                      {/* Same reason as the shortlist button: it used to share its name with
                          the shortlist retry, and the two are rendered together. */}
                      {te ? "షార్ట్‌లిస్ట్ మళ్లీ లోడ్ చేయండి" : "Reload shortlist"}
                    </button>
                  )}
                </div>
              )}

              {savedSearchPanelOpen && (
                <div id="saved-search-panel" className="mt-3 space-y-2 border-t border-slate-100 pt-3">
                  {!sessionReady || !savedSearchesLoaded ? (
                    <p role="status" className="text-sm text-slate-500">{te ? "Saved searches లోడ్ అవుతున్నాయి…" : "Loading saved searches…"}</p>
                  ) : !myTsapId || !sessionAuthenticated ? (
                    <div className="rounded-xl bg-slate-50 p-3 text-sm text-slate-700">
                      <p>{te ? "Saved searches మీ ఖాతా‌లోనే ఉంటాయి. వాటిని చూడటానికి login చేయండి." : "Saved searches are private to your account. Sign in to view them."}</p>
                      <Link href="/login?next=%2Fmatches" className="mt-2 inline-flex min-h-11 items-center font-bold text-maroon underline">{te ? "Login" : "Sign in"}</Link>
                    </div>
                  ) : savedSearchesLoadError ? (
                    <p role="alert" className="rounded-xl bg-amber-50 p-3 text-sm text-amber-950">{te ? "Saved searches లోడ్ కాలేదు. పైన ఉన్న బటన్ ఉపయోగించండి." : "Saved searches could not be loaded. Use the button above."}</p>
                  ) : savedSearches.length === 0 ? (
                    <p className="rounded-xl bg-slate-50 p-3 text-sm text-slate-600">{te ? "ఇంకా saved searches లేవు. ప్రస్తుత ఫిల్టర్లను సేవ్ చేయవచ్చు." : "No saved searches yet. Save the current filters to return to them later."}</p>
                  ) : (<>
                    <Link href="/saved-searches" className="inline-flex min-h-11 items-center rounded-xl border border-slate-300 bg-white px-3 text-xs font-bold text-slate-800">
                      {te ? "Alerts, కొత్తవి చేయండి" : "Manage alerts and what is new"}
                    </Link>
                    {savedSearches.map((savedSearch) => {
                    const legacyAlertNeedsConsent = savedSearch.alert === true && !savedSearch.alert_consent_at;
                    const alertsEnabled = savedSearch.alert === true && Boolean(savedSearch.alert_consent_at);
                    const previewCount = Math.max(0, Number(savedSearch.new_matches) || 0);
                    const previewText = alertsEnabled
                      ? (te ? `${previewCount} కొత్త matches` : `${previewCount} new matches`)
                      : (previewCount >= 5 ? (te ? "5+ ప్రొఫైల్స్ సరిపోతున్నాయి" : "5+ matching profiles") : (te ? `${previewCount} ప్రొఫైల్స్ సరిపోతున్నాయి` : `${previewCount} matching profiles`));
                    return (
                      <article key={savedSearch.search_id} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div className="min-w-0 flex-1">
                            <h3 className="break-words text-sm font-bold text-slate-900">{savedSearch.name}</h3>
                            <p className="mt-1 text-xs leading-relaxed text-slate-600">{summarizeSavedSearch(savedSearch.filters || {}, te)}</p>
                            <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
                              <span className="rounded-full bg-white px-2.5 py-1 font-semibold text-slate-700">{previewText}</span>
                              <span className={`rounded-full px-2.5 py-1 font-bold ${alertsEnabled ? "bg-amber-100 text-amber-900" : "bg-emerald-100 text-emerald-900"}`}>
                                {alertsEnabled
                                  ? (te ? "Notifications ఆన్" : "Notifications on")
                                  : legacyAlertNeedsConsent
                                    ? (te ? "ఒప్పుకోలు వెరిఫికేషన్ వరకు alerts నిలిపివేశారు" : "Alerts paused pending recorded consent")
                                    : (te ? "Notifications ఆఫ్" : "Notifications off")}
                              </span>
                            </div>
                          </div>
                          <div className="flex flex-wrap items-center gap-2">
                            <button type="button" onClick={() => applySavedSearch(savedSearch)} className="min-h-11 rounded-lg bg-indigo-700 px-3 text-xs font-bold text-white">{te ? "వర్తింపజేయి" : "Apply"}</button>
                            {savedSearch.alert === true && (
                              <button type="button" onClick={() => void turnOffSavedSearchAlerts(savedSearch)} disabled={turningOffAlertId === savedSearch.search_id} className="min-h-11 rounded-lg border border-amber-300 bg-white px-3 text-xs font-bold text-amber-900 disabled:opacity-50">
                                {turningOffAlertId === savedSearch.search_id
                                  ? (te ? "ఆఫ్ చేస్తోంది…" : "Turning off…")
                                  : alertsEnabled
                                    ? (te ? "Alerts ఆఫ్" : "Turn off alerts")
                                    : (te ? "పాత alert సెట్టింగ్ డిలీట్ చేయండి" : "Clear legacy alert setting")}
                              </button>
                            )}
                            <button type="button" onClick={() => void deleteSavedSearch(savedSearch)} disabled={deletingSearchId === savedSearch.search_id} className="min-h-11 rounded-lg border border-rose-200 bg-white px-3 text-xs font-bold text-rose-700 disabled:opacity-50">
                              {deletingSearchId === savedSearch.search_id ? (te ? "తొలగిస్తోంది…" : "Deleting…") : confirmDeleteSearchId === savedSearch.search_id ? (te ? "తొలగింపు కన్ఫర్మ్ చేయండి" : "Confirm delete") : (te ? "తొలగించు" : "Delete")}
                            </button>
                          </div>
                        </div>
                        {confirmDeleteSearchId === savedSearch.search_id && (
                          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-rose-100 bg-white p-2 text-xs text-slate-700">
                            <span>{alertsEnabled
                              ? (te ? "తొలగిస్తే ఈ saved searchకు వచ్చే alerts కూడా ఆగుతాయి." : "Deleting also stops future alerts for this saved search.")
                              : legacyAlertNeedsConsent
                                ? (te ? "ఈ పాత searchకు స్పష్టమైన alert ఒప్పుకోలు నమోదు అవ్వలేదు; search మాత్రమే డిలీట్ అవుతుంది." : "No explicit alert consent is recorded for this legacy search; this search will be deleted.")
                                : (te ? "ఈ saved search మాత్రమే డిలీట్ అవుతుంది." : "Only this saved search will be deleted.")}</span>
                            <button type="button" onClick={() => setConfirmDeleteSearchId("")} className="min-h-11 rounded-lg px-3 font-bold text-slate-700 underline">{te ? "రద్దు" : "Cancel"}</button>
                          </div>
                        )}
                      </article>
                    );
                      })}
                    </>)}
                </div>
              )}
            </section>

            {/* Clarity Banner - Numbers ivvamu */}
            <div className="mv-note flex flex-col gap-3 text-xs sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2.5">
                <span className="text-xl"><Lock aria-hidden="true" className="h-5 w-5" /></span>
                <div>
                  <span className="font-bold text-maroon">{te ? "ఫోన్ నంబర్ల గోప్యత రూల్: " : "Phone privacy: "}</span>
                  <span className="text-slate-700">{te ? "మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం. నేరుగా నంబర్లు చూపించం; యజమాని ఒప్పుకోలు మరియు ప్లాన్ రూల్స్ అప్లై అవుతాయి." : "The first 3 contact requests are free. Phone numbers are not shown directly; sharing follows the profile owner’s consent and plan rules."}</span>
                </div>
              </div>
              <Link href="/pricing" className="mv-btn mv-btn--gold min-h-11 shrink-0 self-start px-3.5 text-xs sm:self-auto">
                {te ? "ప్లాన్లు చూడండి →" : "View plans →"}
              </Link>
            </div>

            {/* Signed-in members can pick up where they left off. Private to the account. */}
            {!!sessionAuthenticated && !!myTsapId && !loading && (
              <ProfileRail kind="recent" viewerId={myTsapId} />
            )}

            </section>
          </div>
        </div>
      </div>

      {/* ---------- Mobile Filter Bottom-Sheet Modal ---------- */}
      {sheet && createPortal(
        <div className="fixed inset-0 z-[80] bg-black/60 backdrop-blur-xs flex items-end justify-center lg:hidden animate-fade">
          <div
            ref={filterSheetRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="matches-filter-sheet-title"
            tabIndex={-1}
            className="bg-white w-full max-h-[85vh] rounded-t-3xl flex flex-col shadow-2xl overflow-hidden animate-slideUp"
          >
            {/* Modal Header */}
            <div className="shrink-0 p-4 border-b border-slate-100 flex items-center justify-between">
              <div className="font-black text-sm text-slate-900 flex items-center gap-1.5">
                <span><SlidersHorizontal aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" /></span>
                <span id="matches-filter-sheet-title">{te ? "అధునాతన ఫిల్టర్లు" : "Advanced filters"}</span>
              </div>
              <button
                type="button"
                onClick={closeFilterSheet}
                aria-label={te ? "ఫిల్టర్ ప్యానెల్ క్లోజ్ చేయండి" : "Close filter panel"}
                style={{ minWidth: 44, minHeight: 44, flexShrink: 0 }}
                className="inline-flex items-center justify-center rounded-full bg-slate-100 font-bold text-slate-700"
              >
                ✕
              </button>
            </div>

            {/* Tabbed Navigation */}
            <div className="flex shrink-0 flex-wrap border-b border-slate-100 bg-slate-50">
              {[
                { k: "basic", l: te ? "ప్రాథమిక" : "Basics" },
                { k: "caste", l: te ? "కులం" : "Community" },
                { k: "location", l: te ? "స్థలం" : "Place" },
                { k: "career", l: te ? "ఉద్యోగం" : "Career" },
                // Hindu-only tab: a Muslim or Christian search must not offer it (FLT-05).
                ...(hinduSelected ? [{ k: "astro", l: te ? "జ్యోతిషం" : "Astrology" }] : []),
              ].map((t) => (
                <button type="button"
                  key={t.k}
                  onClick={() => setMobileFilterTab(t.k as any)}
                  className={`min-h-11 shrink-0 border-b-2 px-4 py-2.5 text-xs font-bold transition ${
                    mobileFilterTab === t.k ? "border-maroon text-maroon bg-white" : "border-transparent text-slate-600"
                  }`}
                >
                  {t.l}
                </button>
              ))}
            </div>

            {/* Modal Tab Content */}
            <div className="min-h-0 p-4 overflow-y-auto flex-1 space-y-4">
              {mobileFilterTab === "basic" && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-xs font-bold text-slate-800 mb-1">{te ? "వధువు / వరుడు" : "Gender"}:</label>
                    <div className="grid grid-cols-3 gap-2">
                      {[
                        { v: "", l: te ? "అన్నీ" : "All" },
                        { v: "Bride", l: te ? "వధువు" : "Bride" },
                        { v: "Groom", l: te ? "వరుడు" : "Groom" },
                      ].map((g) => (
                        <button type="button"
                          key={g.v}
                          onClick={() => setF("gender", g.v)}
                          className={`py-2 rounded-xl text-xs font-bold border text-center ${
                            filters.gender === g.v ? "bg-maroon text-white border-maroon" : "bg-slate-50 text-slate-700 border-slate-200"
                          }`}
                        >
                          {g.l}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-slate-800 mb-1">{te ? "వైవాహిక స్టేటస్" : "Marital status"}:</label>
                    <div className="grid grid-cols-2 gap-2">
                      {MARITAL_STATUS_FILTER_OPTIONS.map((option) => {
                        const selected = isMaritalFilterOptionSelected(filters.marital_status, option.value);
                        return (
                          <button
                            key={option.value}
                            type="button"
                            aria-pressed={selected}
                            onClick={() => setF("marital_status", selected ? "" : option.value)}
                            className={`min-h-11 py-2 px-3 rounded-xl text-xs font-bold border text-center ${
                              selected ? "bg-maroon text-white border-maroon" : "bg-slate-50 text-slate-700 border-slate-200"
                            }`}
                          >
                            {te ? option.te : option.en}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs font-bold mb-1">
                      <span>{te ? "వయస్సు" : "Age"}:</span>
                      <span className="text-maroon">
                        {filters.age_min} - {filters.age_max} {te ? "సం." : "yrs"}
                      </span>
                    </div>
                    {ageControls}
                  <div className="grid grid-cols-2 gap-2 border-t border-slate-100 pt-3">
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "కనిష్ఠ ఎత్తు" : "Min Height"}</span>
                      <select aria-label={te ? "కనిష్ఠ ఎత్తు" : "Min Height"}
                        value={filters.height_min || ""}
                        onChange={(e) => setRangeFilter("height_min", e.target.value)}
                        className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium"
                      >
                        <option value="">{te ? "ఏదైనా" : "Any"}</option>
                        {HEIGHTS.map((height) => <option key={height} value={height}>{heightLabel(height)}</option>)}
                      </select>
                    </label>
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "గరిష్ఠ ఎత్తు" : "Max Height"}</span>
                      <select aria-label={te ? "గరిష్ఠ ఎత్తు" : "Max Height"}
                        value={filters.height_max || ""}
                        onChange={(e) => setRangeFilter("height_max", e.target.value)}
                        className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium"
                      >
                        <option value="">{te ? "ఏదైనా" : "Any"}</option>
                        {HEIGHTS.map((height) => <option key={height} value={height}>{heightLabel(height)}</option>)}
                      </select>
                    </label>
                    {heightAdjusted && <p role="status" className="text-xs leading-relaxed text-amber-900 sm:col-span-2">{te ? "కనిష్ఠ ఎత్తు Max Heightను మించకూడదు. రెండు పరిమితులను సమానంగా మార్చాం." : "Minimum height cannot exceed maximum height. Both limits have been set to the selected height."}</p>}
                  </div>
                  </div>

                  <div className="space-y-3 border-t border-slate-100 pt-3">
                    <p className="text-xs font-black text-slate-900">{te ? "మరిన్ని ఎంపికలు" : "More options"}</p>
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "మాతృభాష" : "Mother tongue"}</span>
                      <select aria-label={te ? "మాతృభాష" : "Mother tongue"} value={filters.mother_tongue || ""} onChange={(e) => setF("mother_tongue", e.target.value)} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium">
                        <option value="">{te ? "ఏదైనా" : "Any"}</option>
                        {["Telugu", "Hindi", "Urdu", "Tamil", "Kannada", "Malayalam", "English"].map((language) => <option key={language} value={language}>{language}</option>)}
                      </select>
                    </label>
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "కుటుంబ రకం" : "Family type"}</span>
                      <select aria-label={te ? "కుటుంబ రకం" : "Family type"} value={filters.family_type || ""} onChange={(e) => setF("family_type", e.target.value)} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium">
                        <option value="">{te ? "ఏదైనా" : "Any"}</option>
                        <option value="Nuclear">{te ? "చిన్న కుటుంబం" : "Nuclear"}</option>
                        <option value="Joint">{te ? "ఉమ్మడి కుటుంబం" : "Joint"}</option>
                      </select>
                    </label>
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "ఆహారపు అలవాటు" : "Diet"}</span>
                      <select aria-label={te ? "ఆహారపు అలవాటు" : "Diet"} value={filters.diet || ""} onChange={(e) => setF("diet", e.target.value)} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium">
                        <option value="">{te ? "ఏదైనా" : "Any"}</option>
                        <option value="Vegetarian">{te ? "శాఖాహారం" : "Vegetarian"}</option>
                        <option value="Non-Vegetarian">{te ? "మాంసాహారం" : "Non-vegetarian"}</option>
                      </select>
                      <span className="block text-[11px] font-normal leading-snug text-slate-600">{te ? "సభ్యులు ఎంటర్ చేసిన వివరం మాత్రమే; తెలియజేయని ప్రొఫైల్‌లు ఎంపికలోకి రావు." : "Member-entered only; profiles that have not shared a diet are not included in a selection."}</span>
                    </label>
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "ప్రొఫైల్ పూర్తి శాతం" : "Profile completeness"}</span>
                      <select aria-label={te ? "ప్రొఫైల్ పూర్తి శాతం" : "Profile completeness"} value={String(filters.min_completeness || 0)} onChange={(e) => setF("min_completeness", Number(e.target.value))} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium">
                        <option value="0">{te ? "ఏదైనా" : "Any"}</option>
                        <option value="50">50%+</option>
                        <option value="70">70%+</option>
                        <option value="90">90%+</option>
                      </select>
                    </label>
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "రికార్డ్ అయిన వెరిఫికేషన్ రికార్డు" : "Verification record on file"}</span>
                      <select aria-label={te ? "రికార్డ్ అయిన వెరిఫికేషన్ రికార్డు" : "Verification record on file"} value={filters.verification_level || ""} onChange={(e) => setF("verification_level", e.target.value)} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium">
                        <option value="">{te ? "ఏదైనా" : "Any"}</option>
                        <option value="phone,photo,id">{te ? "ఫోన్ OTP లేదా అంతకంటే ఎక్కువ" : "Phone OTP or more"}</option>
                        <option value="photo,id">{te ? "ఫోటో రివ్యూ లేదా ID రివ్యూ" : "Photo review or ID review"}</option>
                        <option value="id">{te ? "ID రివ్యూ రికార్డ్" : "ID review recorded"}</option>
                      </select>
                      <span className="block text-[11px] font-normal leading-snug text-slate-600">{te ? "ఇది మేము ఎంటర్ చేసిన రివ్యూ మాత్రమే. వ్యక్తి ఐడీ లేదా సెక్యూరిటీకు హామీ కాదు; వివరాలను మీరే కన్ఫర్మ్ చేసుకోండి." : "This shows only the review we recorded. It is not a guarantee of identity or safety; confirm details yourself."}</span>
                    </label>
                    <label className={`flex min-h-11 items-start gap-3 rounded-xl bg-slate-50 p-3 text-xs font-bold text-slate-800 ${sessionAuthenticated ? "" : "opacity-70"}`}>
                      <input type="checkbox" disabled={!sessionAuthenticated} aria-describedby="mv-hide-viewed-reason-m" checked={Boolean(filters.exclude_viewed)} onChange={(e) => setF("exclude_viewed", e.target.checked)} className="mt-0.5 h-5 w-5 shrink-0 accent-[#7A0C2E] disabled:cursor-not-allowed" />
                      <span className="min-w-0">{te ? "నేను ఇప్పటికే చూసిన ప్రొఫైల్‌లను దాచండి" : "Hide profiles I have already viewed"}
                        <span id="mv-hide-viewed-reason-m" className="block text-[11px] font-normal leading-snug text-slate-600">{te ? "సైన్ ఇన్ అయినప్పుడు పనిచేస్తుంది." : "Works when you are signed in."}</span>
                      </span>
                    </label>
                    <label className={`flex min-h-11 items-start gap-3 rounded-xl bg-slate-50 p-3 text-xs font-bold text-slate-800 ${sessionAuthenticated ? "" : "opacity-70"}`}>
                      <input type="checkbox" disabled={!sessionAuthenticated} aria-describedby="mv-hide-requested-reason-m" checked={Boolean(filters.exclude_interested)} onChange={(e) => setF("exclude_interested", e.target.checked)} className="mt-0.5 h-5 w-5 shrink-0 accent-[#7A0C2E] disabled:cursor-not-allowed" />
                      <span className="min-w-0">{te ? "నాతో రిక్వెస్ట్ ఉన్న ప్రొఫైల్‌లను దాచండి" : "Hide profiles I have a request with"}
                        <span id="mv-hide-requested-reason-m" className="block text-[11px] font-normal leading-snug text-slate-600">{te ? "సైన్ ఇన్ అయినప్పుడు పనిచేస్తుంది." : "Works when you are signed in."}</span>
                      </span>
                    </label>
                  </div>
                </div>
              )}

              {mobileFilterTab === "caste" && (
                <div className="space-y-3">
                  <label className="block space-y-1">
                    <span className="block text-xs font-bold text-slate-800">{te ? "మతం" : "Religion"}</span>
                    <select
                      value={filters.religion || ""}
                      onChange={(e) => changeReligion(e.target.value)}
                      className="min-h-11 w-full bg-white border border-slate-200 rounded-xl px-3 text-sm"
                    >
                      <option value="">{te ? "అన్ని మతాలు" : "All religions"}</option>
                      {RELIGIONS.map((religion) => <option key={religion} value={religion}>{religion}</option>)}
                    </select>
                  </label>
                  <input aria-label={te ? "కులం వెతకండి..." : "Search communities..."}
                    type="text"
                    placeholder={te ? "కులం వెతకండి..." : "Search communities..."}
                    value={casteSearch}
                    onChange={(e) => setCasteSearch(e.target.value)}
                    className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs"
                  />
                  <div className="max-h-60 overflow-y-auto space-y-1">
                    {filteredCastesList.map((c) => {
                      const checked = isMultiSelected("caste", c);
                      return (
                        <label key={c} className="flex min-h-11 items-center justify-between p-2 rounded-xl text-xs bg-slate-50 cursor-pointer">
                          <div className="flex items-center gap-2">
                            <input type="checkbox" checked={checked} onChange={() => toggleMulti("caste", c)} className="accent-[#7A0C2E] rounded" />
                            <span className="font-bold text-slate-800">{te ? (CASTE_TELUGU[c] || c) : c}</span>
                          </div>
                          {englishBracket(te ? (CASTE_TELUGU[c] || c) : c, c, te, Boolean(CASTE_TELUGU[c])) && <span className="text-slate-500 text-[11px]">{englishBracket(te ? (CASTE_TELUGU[c] || c) : c, c, te, Boolean(CASTE_TELUGU[c]))}</span>}
                        </label>
                      );
                    })}
                  </div>
                  {visibleSubcastes.length > 0 && (
                    <div className="space-y-2 border-t border-slate-100 pt-3">
                      <label className="block text-xs font-bold text-slate-800">{te ? "ఉపకులం" : "Sub-caste"}</label>
                      <div className="max-h-40 overflow-y-auto space-y-1">
                        {visibleSubcastes.map((subCaste) => {
                          const checked = isMultiSelected("sub_caste", subCaste);
                          return (
                            <label key={subCaste} className="flex min-h-11 items-center gap-2 rounded-xl bg-slate-50 p-2 text-xs cursor-pointer">
                              <input aria-label={te ? "ఉపకులం" : "Sub-caste"} type="checkbox" checked={checked} onChange={() => toggleMulti("sub_caste", subCaste)} className="accent-[#7A0C2E] rounded" />
                              <span className="font-medium text-slate-800">{subCaste}</span>
                            </label>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {mobileFilterTab === "location" && (
                <div className="space-y-3">
                  <div className="flex gap-2">
                    {[
                      { v: "", l: te ? "అన్నీ" : "All" },
                      { v: "TS", l: `TS (${TS_DISTRICTS.length})` },
                      { v: "AP", l: `AP (${AP_DISTRICTS.length})` },
                    ].map((st) => (
                      <button type="button"
                        key={st.v}
                        onClick={() => setF("state", st.v)}
                        className={`flex-1 py-1.5 text-xs font-bold rounded-xl border text-center ${
                          filters.state === st.v ? "bg-maroon text-white border-maroon" : "bg-slate-50 text-slate-700 border-slate-200"
                        }`}
                      >
                        {st.l}
                      </button>
                    ))}
                  </div>
                  <input aria-label={te ? "జిల్లా వెతకండి..." : "Search districts..."}
                    type="text"
                    placeholder={te ? "జిల్లా వెతకండి..." : "Search districts..."}
                    value={districtSearch}
                    onChange={(e) => setDistrictSearch(e.target.value)}
                    className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs"
                  />
                  <div className="max-h-60 overflow-y-auto space-y-1">
                    {filteredDistrictsList.map((d) => {
                      const checked = isMultiSelected("district", d);
                      return (
                        <label key={d} className="flex min-h-11 items-center justify-between p-2 rounded-xl text-xs bg-slate-50 cursor-pointer">
                          <div className="flex items-center gap-2">
                            <input type="checkbox" checked={checked} onChange={() => toggleMulti("district", d)} className="accent-[#7A0C2E] rounded" />
                            <span className="font-bold text-slate-800">{te ? (DISTRICT_TELUGU[d] || d) : d}</span>
                          </div>
                          {englishBracket(te ? (DISTRICT_TELUGU[d] || d) : d, d, te, Boolean(DISTRICT_TELUGU[d])) && <span className="text-slate-500 text-[11px]">{englishBracket(te ? (DISTRICT_TELUGU[d] || d) : d, d, te, Boolean(DISTRICT_TELUGU[d]))}</span>}
                        </label>
                      );
                    })}
                  </div>

                  <div className="grid grid-cols-1 gap-3 border-t border-slate-100 pt-3 sm:grid-cols-2">
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "నగరం / ఊరు" : "City or town"}</span>
                      <input type="text" maxLength={60} value={filters.city || ""} onChange={(e) => setF("city", e.target.value)} placeholder={te ? "ఉదా: హైదరాబాద్" : "e.g. Hyderabad"} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium" />
                    </label>
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "దేశం" : "Country"}</span>
                      <input type="text" maxLength={60} value={filters.country || ""} onChange={(e) => setF("country", e.target.value)} placeholder={te ? "ఉదా: USA" : "e.g. USA"} className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium" />
                    </label>
                  </div>
                </div>
              )}

              {mobileFilterTab === "career" && (
                <div className="space-y-3">
                  <label className="block text-xs font-bold text-slate-800">{te ? "ఉద్యోగం / ఉద్యోగ రంగం" : "Occupation / industry"}:</label>
                  <div className="grid grid-cols-2 gap-2">
                    {(isGroomGender(filters.gender) ? ["Not Working / Student", ...WORK_TYPES] : ["Housewife / Homemaker (గృహిణి)", "Not Working / Student", ...WORK_TYPES]).map((wt) => {
                      const checked = isMultiSelected("job", wt);
                      return (
                        <label key={wt} className="flex min-h-11 min-w-0 items-center gap-2 p-2 rounded-xl text-xs bg-slate-50 cursor-pointer">
                          <input type="checkbox" checked={checked} onChange={() => toggleMulti("job", wt)} className="h-4 w-4 shrink-0 accent-[#7A0C2E] rounded" />
                          <span className="min-w-0 whitespace-normal break-words">{wt === "Housewife / Homemaker (గృహిణి)" ? (te ? "గృహిణి" : "Housewife / homemaker") : te ? (WORK_TYPE_TELUGU[wt] || (wt === "Not Working / Student" ? "పని చేయడం లేదు / విద్యార్థి" : wt)) : wt}</span>
                        </label>
                      );
                    })}
                  </div>
                  <div className="space-y-2 border-t border-slate-100 pt-3">
                    <label className="block text-xs font-bold text-slate-800">{te ? "ఎడ్యుకేషన్" : "Education"}</label>
                    <input aria-label={te ? "ఎడ్యుకేషన్‌ను వెతకండి..." : "Search education..."}
                      type="search"
                      value={educationSearch}
                      onChange={(e) => setEducationSearch(e.target.value)}
                      placeholder={te ? "ఎడ్యుకేషన్‌ను వెతకండి..." : "Search education..."}
                      className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm"
                    />
                    <div className="max-h-40 overflow-y-auto space-y-1">
                      {filteredEducationsList.map((education) => {
                        const checked = isMultiSelected("education", education);
                        return (
                          <label key={education} className="flex min-h-11 items-center gap-2 rounded-xl bg-slate-50 p-2 text-xs cursor-pointer">
                            <input type="checkbox" checked={checked} onChange={() => toggleMulti("education", education)} className="accent-[#7A0C2E] rounded" />
                            <span>{te ? (EDUCATION_TELUGU[education] || education) : education}</span>
                          </label>
                        );
                      })}
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2 border-t border-slate-100 pt-3">
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "మినిమమ్ వార్షిక ఇన్‌కమ్" : "Minimum annual income"}</span>
                      <select
                        value={String(filters.salary_min || 0)}
                        onChange={(e) => setRangeFilter("salary_min", Number(e.target.value))}
                        className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium"
                      >
                        <option value="0">{te ? "ఏదైనా" : "Any"}</option>
                        {SALARIES_DETAILED.filter((salary) => salary.minLakhs > 0).map((salary) => (
                          <option key={salary.id} value={String(Math.round(salary.minLakhs * 100_000))}>
                            {salaryFloorLabel(Math.round(salary.minLakhs * 100_000), te)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="block space-y-1 text-xs font-bold text-slate-800">
                      <span>{te ? "మాక్స్ వార్షిక ఇన్‌కమ్" : "Maximum annual income"}</span>
                      <select
                        value={String(filters.salary_max || 0)}
                        onChange={(e) => setRangeFilter("salary_max", Number(e.target.value))}
                        className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium"
                      >
                        {SALARY_CEILING_VALUES.map((value) => (
                          <option key={value} value={value}>{salaryCeilingLabel(value, te)}</option>
                        ))}
                      </select>
                    </label>
                  </div>
                </div>
              )}

              {hinduSelected && mobileFilterTab === "astro" && (
                <div className="space-y-3">
                  <label className="block space-y-1 text-xs font-bold text-slate-800">
                    <span>{te ? "రాశి" : "Rasi"}</span>
                    <select
                      value={filters.rasi || ""}
                      onChange={(e) => setF("rasi", e.target.value)}
                      className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium"
                    >
                      <option value="">{te ? "అన్ని రాశులు" : "All rasis"}</option>
                      {RASIS.map((rasi) => <option key={rasi.en} value={rasi.en}>{te ? `${rasi.te} (${rasi.en})` : rasi.display}</option>)}
                    </select>
                  </label>
                  <label className="block space-y-1 text-xs font-bold text-slate-800">
                    <span>{te ? "దోషం (ప్రొఫైల్‌లో ఎంటర్ చేసిన పదం)" : "Dosham (member-entered text)"}</span>
                    <input
                      type="text"
                      maxLength={80}
                      value={filters.dosham || ""}
                      onChange={(e) => setF("dosham", e.target.value)}
                      placeholder={te ? "ప్రొఫైల్‌లో ఉన్న పదాన్ని ఎంటర్ చేయండి" : "Enter text shown in a profile"}
                      className="min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium"
                    />
                  </label>
                  <p className="rounded-xl bg-amber-50 p-3 text-[11px] leading-relaxed text-amber-900">
                    {te
                      ? "ఈ వివరాలు సభ్యులు స్వయంగా ఇచ్చినవి. ఇవి అనుకూలత స్కోరు లేదా వివాహ ఫలితాన్ని సూచించవు."
                      : "These are member-provided details, not a compatibility score or prediction. Missing information remains unknown."}
                  </p>
                  <label className="block text-xs font-bold text-slate-800">{te ? "నక్షత్రం ఎంచుకోండి" : "Select a nakshatra"}:</label>
                  <div className="max-h-60 overflow-y-auto space-y-1">
                    {NAKSHATRAS.map((st) => {
                      const checked = isMultiSelected("star", st.en);
                      return (
                        <label key={st.en} className="flex min-h-11 min-w-0 items-center gap-2 p-2 rounded-xl text-xs bg-slate-50 cursor-pointer">
                          <input type="checkbox" checked={checked} onChange={() => toggleMulti("star", st.en)} className="accent-[#7A0C2E] rounded" />
                          <span>
                            <Star aria-hidden="true" className="mr-1 inline h-3.5 w-3.5" />{te ? `${st.te} (${st.en})` : st.en}
                          </span>
                        </label>
                      );
                    })}
                  </div>
                  <div className="space-y-2 border-t border-slate-100 pt-3">
                    <label className="flex min-h-11 items-start gap-3 rounded-xl bg-slate-50 p-3 text-xs font-bold text-slate-800">
                      <input type="checkbox" checked={Boolean(filters.skip_same_gothram)} onChange={(e) => setF("skip_same_gothram", e.target.checked)} className="mt-0.5 h-5 w-5 shrink-0 accent-[#7A0C2E]" />
                      <span className="min-w-0">{te ? "నా గోత్రంతో సమానమైన ప్రొఫైల్‌లను తప్పించండి" : "Skip profiles with the same gothram as mine"}
                        <span className="block text-[11px] font-normal leading-snug text-slate-600">{te ? "ఐచ్ఛికం. మీ ప్రొఫైల్‌లోని గోత్రం ఆధారంగా. గోత్రం చూపని ప్రొఫైల్‌లు ఫలితాల్లోనే ఉంటాయి; మీది రిజిస్టర్ కాకపోతే ఏదీ దాచబడదు." : "Optional. Uses the gothram in your own profile. Profiles with no gothram shown stay in the results; if yours is not filled in, nothing is hidden."}</span>
                      </span>
                    </label>
                  </div>
                </div>
              )}
            </div>

            {/* Modal Bottom Actions */}
            <div className="shrink-0 p-4 border-t border-slate-100 flex items-center gap-3 bg-white">
              <button type="button" onClick={clearAllFilters} className="flex-1 py-3 rounded-xl border border-slate-200 text-slate-700 text-xs font-bold">
                {te ? "రీసెట్ చేయండి" : "Reset"}
              </button>
              <button type="button" onClick={closeFilterSheet} className="flex-2 py-3 rounded-xl maroon-gradient text-white text-xs font-bold shadow-md">
                {signinRequired
                  ? (te ? "ఫిల్టర్లు వర్తింపజేయండి" : "Apply filters")
                  : (te ? `ఫిల్టర్లు వర్తింపజేయండి (${total})` : `Apply filters (${total})`)}
              </button>
            </div>
          </div>
        </div>, document.body
      )}

      {saveSearchDialogOpen && typeof document !== "undefined" && createPortal(
        <div className="fixed inset-0 z-[100] flex items-end justify-center bg-slate-950/55 p-0 sm:items-center sm:p-4">
          <div role="dialog" aria-modal="true" aria-labelledby="save-search-dialog-title" className="max-h-[90dvh] w-full max-w-md overflow-y-auto rounded-t-3xl bg-white p-5 shadow-2xl sm:rounded-3xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 id="save-search-dialog-title" className="text-lg font-black text-slate-900">{te ? "ఈ వెతుకుడును సేవ్ చేయండి" : "Save this search"}</h2>
                <p className="mt-1 text-sm text-slate-600">{te ? "ఈ పేరు మీ ఖాతా‌లో ప్రైవేట్‌గా ఉంటుంది." : "This name and its filters are saved privately to your account."}</p>
              </div>
              <button type="button" onClick={() => setSaveSearchDialogOpen(false)} aria-label={te ? "క్లోజ్ చేయండి" : "Close dialog"} className="grid min-h-11 min-w-11 place-items-center rounded-full bg-slate-100 text-lg">×</button>
            </div>
            <form
              className="mt-4 space-y-4"
              onSubmit={(event) => { event.preventDefault(); void saveCurrentSearch(); }}
            >
              <label className="block space-y-1.5 text-sm font-bold text-slate-800">
                <span>{te ? "వెతుకుడు పేరు" : "Search name"}</span>
                <input
                  type="text"
                  required
                  minLength={2}
                  maxLength={40}
                  autoFocus
                  value={saveSearchName}
                  onChange={(event) => setSaveSearchName(event.target.value)}
                  placeholder={te ? "ఉదా: హైదరాబాద్‌లో ఉద్యోగులు" : "e.g. Professionals in Hyderabad"}
                  className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-maroon/30"
                />
              </label>
              <div className="rounded-xl border border-emerald-100 bg-emerald-50 p-3 text-xs leading-relaxed text-emerald-950">
                {te
                  ? "ఈ saved search మీ ఖాతా‌లో మాత్రమే ఉంటుంది. Notifications, WhatsApp సందేశాలు లేదా ఇతర alerts పంపము."
                  : "This saved search stays in your account. It will not enable notifications, WhatsApp messages, or other alerts."}
              </div>
              {(filters.exclude_viewed || filters.exclude_interested || filters.skip_same_gothram || Number(filters.min_completeness) > 0) && (
                <p className="rounded-xl bg-amber-50 p-3 text-xs leading-relaxed text-amber-900">
                  {te
                    ? "చూసినవి/రిక్వెస్ట్ ఉన్నవి దాచడం, గోత్రం తప్పించడం, ప్రొఫైల్ శాతం ఎంపికలు saved searchలో స్టోరేజ్ కావు. మిగతా ఫిల్టర్లు స్టోరేజ్ అవుతాయి."
                    : "Hide-viewed, hide-requests, same-gothram and profile-completeness options are not stored in saved searches. The other filters are."}
                </p>
              )}
              {savedSearchNotice?.tone === "error" && (
                <p role="alert" className="text-sm font-semibold text-rose-700">{savedSearchNotice.text}</p>
              )}
              <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                <button type="button" onClick={() => setSaveSearchDialogOpen(false)} disabled={savingSearch} className="min-h-11 rounded-xl border border-slate-200 px-4 text-sm font-bold text-slate-700 disabled:opacity-50">
                  {te ? "రద్దు" : "Cancel"}
                </button>
                <button type="submit" disabled={savingSearch || !saveSearchName.trim() || savedSearches.length >= 20} className="min-h-11 rounded-xl maroon-gradient px-4 text-sm font-bold text-white disabled:opacity-50">
                  {savingSearch ? (te ? "సేవ్ చేస్తోంది…" : "Saving…") : (te ? "ప్రైవేట్‌గా సేవ్ చేయండి" : "Save privately")}
                </button>
              </div>
            </form>
          </div>
        </div>, document.body
      )}

      {/* Instant Contact Unlock Modal */}
      {unlockTarget && (unlockTarget.tsap_id || unlockTarget.id) && (
        <QuickUnlockModal
          isOpen={!!unlockTarget}
          target={{
            tsap_id: String(unlockTarget.tsap_id || unlockTarget.id),
            full_name: unlockTarget.full_name,
            gender: unlockTarget.gender,
            age: unlockTarget.age,
            caste: unlockTarget.caste,
            district: unlockTarget.district,
            job: unlockTarget.job,
            photo_url: unlockTarget.photo_url,
          }}
          onClose={() => setUnlockTarget(null)}
          onUnlocked={() => {
            setUnlockTarget(null);
            fetchMatches();
          }}
        />
      )}

      {/* Instant WhatsApp Proposal Modal */}
      {proposalTarget && (proposalTarget.tsap_id || proposalTarget.id) && (
        <WhatsAppProposalModal
          isOpen={!!proposalTarget}
          profile={{
            tsap_id: String(proposalTarget.tsap_id || proposalTarget.id),
            full_name: proposalTarget.full_name,
            gender: proposalTarget.gender,
            age: proposalTarget.age,
            height: proposalTarget.height,
            caste: proposalTarget.caste,
            sub_caste: proposalTarget.sub_caste,
            gothram: proposalTarget.gothram,
            star: proposalTarget.star,
            rasi: proposalTarget.rasi,
            education: proposalTarget.education,
            job: proposalTarget.job,
            company: proposalTarget.company,
            salary: proposalTarget.salary,
            district: proposalTarget.district,
            state: proposalTarget.state,
            marital_status: proposalTarget.marital_status,
            photo_url: proposalTarget.photo_url,
          }}
          onClose={() => setProposalTarget(null)}
        />
      )}
    </div>
  );
}
