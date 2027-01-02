"use client";
/**
 *  MANA VIVAHA — MY ACCOUNT & PROFILE DASHBOARD
 * =====================================================
 * • 100% Profile Completion & In-Place Profile Editor
 * • Streak + Unlocks + Boost + Voice + Jathakam + Share + Alerts
 * • Real-time DB sync and instant match ranking upgrade
 */
import "./workspace.css";
import { createPortal } from "react-dom";
import { useCallback, useEffect, useRef, useState } from "react";
import ProfileReviewPanel from "@/components/ProfileReviewPanel";
import { memberVisibility } from "@/lib/member-visibility";
import { recoveryPromptDismissUntil, recoveryPromptKey, shouldShowRecoveryPrompt } from "@/lib/recovery-email.mjs";
import TrustBadge from "@/components/TrustBadge";
import PhotoFlow from "@/components/PhotoFlow";
import { memberPhotoDecision } from "@/lib/photo-decision.mjs";
import dynamic from "next/dynamic";
import Link from "@/components/LocaleLink";
import Image from "next/image";
import { Bell, BriefcaseBusiness, Cake, ChartNoAxesColumn, ClipboardList, CreditCard, Eye, EyeOff, Flame, Globe, GraduationCap, Handshake, Heart, House, KeyRound, Landmark, Laptop, LockKeyhole, MapPin, Mic, Orbit, Pencil, Share2, Target, Ticket, UserRound, Users, Zap } from "lucide-react";

import ReferralHighlightStrip from "@/components/ReferralHighlightStrip";
import VisitDigest from "@/components/VisitDigest";
const MemberEcosystemHub = dynamic(() => import("@/components/MemberEcosystemHub"), { ssr: false });
const Phase2MemberWorkspace = dynamic(() => import("@/components/Phase2MemberWorkspace"), { ssr: false });
import AuthGate from "@/components/AuthGate";
import { useSession } from "@/lib/auth";
import PushBell from "@/components/PushBell";
import AccountEmailPanel from "@/components/AccountEmailPanel";
import PayBox from "@/components/PayBox";
import MatchAssistant from "@/components/MatchAssistant";
import StoryNudge from "@/components/StoryNudge";
import MemberActivity from "@/components/MemberActivity";
import { apiDisplayMessage, apiGet, apiPost, authHeaders, readApiJson} from "@/lib/api";
//  P0 security fix: /api/profile/{id} (GET+update) and /api/user/delete-account
// now require the owner's X-Tsap-Token server-side (was a zero-auth IDOR that
// leaked raw phone/password_hash/auth_token and allowed anyone to edit/delete
// any profile by guessing a tsap_id). authHeaders() attaches that token.
import { Duo } from "@/lib/duo";
import { useLang } from "@/lib/lang";
import { erasureDeadlineDate, memberTimeZone } from "@/lib/erasure-deadline";
import { useErasureSelfService } from "@/lib/erasure-availability";
import { useMemberId } from "@/lib/member-id";
import Tilt3D from "@/components/Tilt3D";
import SceneStage from "@/components/SceneStage";
import NotificationPrefs from "@/components/NotificationPrefs";
import CommunityChannelSharing from "@/components/CommunityChannelSharing";
import {
  CASTES,
  CASTES_DETAILED,
  CASTE_SUBCASTES,
  CASTE_TELUGU,
  OTHER_COMMUNITY_OPTION,
  EDUCATIONS,
  HEIGHTS,
  JOBS,
  BRIDE_PREFERRED_JOBS,
  GROOM_PREFERRED_JOBS,
  NAKSHATRAS,
  RASIS,
  SALARIES,
  TS_DISTRICTS,
  AP_DISTRICTS,
  OTHER_LOCATIONS,
  OTHER_INDIAN_STATES,
  NRI_COUNTRIES,
  DISTRICTS_BY_STATE,
  DISTRICT_TELUGU,
  WORK_TYPES,
  workTypesForGender,
  heightLabel,
  sortUniqueOptions,
  CHILDREN_OPTIONS,
  isNeverMarriedStatus,
} from "@/lib/telugu-data";

type Row = Record<string, any>;
type Tab = "preferences" | "edit" | "family" | "ledger" | "privacy" | "devices" | "support" | "streak" | "unlocks" | "boost" | "voice" | "jathakam" | "share" | "alerts";

const TABS: [Tab, string, string][] = [
  ["preferences", "Partner Preferences", "కోరుకునే సంబంధం (ప్రిఫరెన్సెస్)"],
  ["edit", "Edit Profile", "నా ప్రొఫైల్ సవరణ"],
  ["family", "Family Hub", "కుటుంబ సహకారం"],
  ["ledger", "Credits & Receipts", "క్రెడిట్ లెడ్జర్ & రసీదులు"],
  ["privacy", "Privacy & Export", "గోప్యత & డేటా ఎక్స్‌పోర్ట్"],
  ["devices", "Devices & Elder Links", "పరికరాలు & పెద్దల లింక్‌లు"],
  ["support", "Support", "సపోర్ట్ టికెట్లు"],
  ["streak", "Streak", "స్ట్రీక్"],
  ["unlocks", "Unlocks", "అన్‌లాక్‌లు"],
  ["boost", "Boost", "బూస్ట్"],
  ["voice", "Voice", "వాయిస్"],
  ["jathakam", "Jathakam", "జాతకం"],
  ["share", "Share", "షేర్"],
  ["alerts", "Alerts", "అలర్ట్స్"],
];

const TAB_ICONS = { preferences: Target, edit: Pencil, family: Users, ledger: CreditCard, privacy: LockKeyhole, devices: KeyRound, support: Ticket, streak: Flame, unlocks: ClipboardList, boost: Zap, voice: Mic, jathakam: Orbit, share: Share2, alerts: Bell };
function AccountTabLabel({ tab, children }: { tab: Tab; children: React.ReactNode }) { const Icon = TAB_ICONS[tab]; return <span className="flex items-center gap-2"><Icon aria-hidden="true" className="h-4 w-4 shrink-0" /><span>{children}</span></span>; }

/**
 * One prompt, once, for a member who could not recover a forgotten password.
 *
 * A member with no verified address has no way back into their account if they forget the
 * password: recovery needs an address to send a code to. Until now nothing ever asked anyone
 * to add one, so the only way to become unrecoverable was to never be asked.
 *
 * This asks on the page a member opens about themselves, and then gets out of the way: nothing
 * for a member with a verified address, nothing for seven days after a dismissal, nothing that
 * blocks any part of the page. It points at the existing form in the privacy tab rather than
 * repeating it, so there is one place that handles the credential, not two.
 */
function RecoveryEmailPrompt({ myId, te, onOpenEmail }: { myId: string; te: boolean; onOpenEmail: () => void }) {
  const [show, setShow] = useState(false);
  const key = recoveryPromptKey(myId);
  useEffect(() => {
    let active = true;
    let dismissedUntil: number | undefined;
    try {
      const raw = localStorage.getItem(key);
      if (raw !== null) dismissedUntil = Number(raw);
    } catch {
      /* storage unavailable: read the profile, the prompt is dismissible for this visit */
    }
    // A live dismissal saves the profile read; the decision below re-checks it with the profile.
    if (!shouldShowRecoveryPrompt({ tsap_id: myId }, dismissedUntil, Date.now())) return;
    void apiGet<Record<string, any>>(`/api/profile/${encodeURIComponent(myId)}`).then((res) => {
      if (!active) return;
      const p = res.ok && res.data && res.data.success === true ? res.data.profile : null;
      setShow(shouldShowRecoveryPrompt(p, dismissedUntil, Date.now()));
    });
    return () => {
      active = false;
    };
  }, [myId, key]);
  if (!show) return null;
  const dismiss = () => {
    try {
      localStorage.setItem(key, String(recoveryPromptDismissUntil(Date.now())));
    } catch {
      /* nothing to store; it will simply show again next visit */
    }
    setShow(false);
  };
  return (
    <div role="status" className="mt-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-stone-800">
      <p className="font-bold">
        {te ? "ఈ account కి వెరిఫై చేసిన email లేదు. పాస్‌వర్డ్ గుర్తులేకపోతే account కి తిరిగి రాలేరు." : "You have no verified email. If you forget your password, there is no way back into your account."}
      </p>
      <p className="mt-1">
        {te ? "ఒక email verify చేయండి — అప్పుడు పాస్‌వర్డ్ గుర్తులేకపోయినా తిరిగి రావచ్చు." : "Verify an email so you can get back in if you forget your password."}
      </p>
      <div className="mt-2 flex flex-wrap gap-2">
        <button type="button" onClick={onOpenEmail} className="focus-brand min-h-11 rounded-xl bg-[#7A0C2E] px-4 text-sm font-bold text-white">
          {te ? "Email verify చేయండి" : "Verify an email"}
        </button>
        <button type="button" onClick={dismiss} className="focus-brand min-h-11 rounded-xl border border-stone-300 px-4 text-sm font-bold">
          {te ? "తర్వాత" : "Later"}
        </button>
      </div>
    </div>
  );
}

export default function MePage() {
  // A stored profile ID is a convenience, not a session: only a verified one
  // may be presented as this visitor's account.
  const { authenticated: sessionAuthenticated, ready: sessionReady } = useSession();
  // The erase card is a promise that the route will accept the call. Ask the
  // route's own answer rather than assuming the flag is set in this environment.
  const erasureSelfService = useErasureSelfService();
  const { lang } = useLang();
  const te = lang === "te";
  const { id: myId } = useMemberId();
  const [tab, setTab] = useState<Tab>("preferences");
  // The success screen and the completion prompt both send a member here to finish
  // their profile, and the form lives behind the "edit" tab. They say so in the link
  // (/me?panel=edit), and only that marker opens the form. Missing fields on their
  // own are not a request to fill them in: a member who lands on plain /me keeps the
  // tab the page opens with. Read once, on the first profile read.
  const tabDefaulted = useRef(false);
  // Public-search state of this account, so "Hide profile" is not the only
  // visible fact and a member can undo it from the same page.
  const [visibility, setVisibility] = useState<"unknown" | "visible" | "hidden" | "pending" | "rejected">("unknown");
  // What the reviewer wrote, and when. Shown verbatim: it is their words, written
  // for the member now that the prompt asks for that, and we do not soften it.
  const [rejectInfo, setRejectInfo] = useState<{ note: string; at: string } | null>(null);
  // A staff decision on this member's photo, from the same profile read that carries the
  // profile decision. The reason fields are the staff's words for the member, so the note
  // is derived in one place (lib/photo-decision.mjs) rather than read off the payload here:
  // a Telugu reader is answered from the Telugu field, and a note written for a colleague
  // is never quoted to the member.
  const [photoDecision, setPhotoDecision] = useState<{ state: string; noteEn: string; noteTe: string; at: string } | null>(null);
  // The photo card lives behind the edit tab, so a member who reads the decision here has
  // nowhere to act on it. This opens that tab and lands on the card. The counter, not a
  // flag, is what re-runs the scroll: a second press while the tab is already open must
  // move the page again, and a flag would have been cleared by the first press.
  const [photoScrollTick, setPhotoScrollTick] = useState(0);
  const openPhotoSection = () => {
    setTab("edit");
    setPhotoScrollTick((n) => n + 1);
  };
  useEffect(() => {
    if (!photoScrollTick) return;
    // Both updates land in one render, so the card is mounted by the time this runs.
    const card = document.getElementById("me-photo_url");
    card?.scrollIntoView({ block: "center", behavior: "smooth" });
    card?.focus({ preventScroll: true });
  }, [photoScrollTick]);
  // Who hid the profile, when it was not the member. The site team and the report-review
  // flag both leave the member hidden and signed in, so this page is the only place they
  // can find out; the staff note stays internal and is never rendered.
  const [hiddenBy, setHiddenBy] = useState<"member" | "staff" | "report_review" | "">("");
  const [restoring, setRestoring] = useState(false);
  const [visibilityMsg, setVisibilityMsg] = useState<{ ok: boolean; text: string } | null>(null);

  // Account Deletion & Marriage Fixed State
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  // A destructive action must not open on "I found my match through Mana Vivaha":
  // a member who confirms without changing the reason had their status set to
  // married_fixed and was congratulated on a wedding. The neutral privacy option
  // is the safe default; the wedding option stays available if they pick it.
  const [deleteReason, setDeleteReason] = useState<string>("privacy_other");
  const [partnerName, setPartnerName] = useState("");
  const [partnerId, setPartnerId] = useState("");
  const [deleteFeedback, setDeleteFeedback] = useState("");
  const [confirmDeleteCheck, setConfirmDeleteCheck] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteSuccessResult, setDeleteSuccessResult] = useState<{
    congratulations: boolean;
    message: string;
  } | null>(null);
  // Erasure (DPDP). Separate state from the hide flow on purpose: the two actions
  // must never share a confirmation, a checkbox or a success message.
  const [showEraseModal, setShowEraseModal] = useState(false);
  const [erasurePreview, setErasurePreview] = useState<any>(null);
  const [erasureLoading, setErasureLoading] = useState(false);
  const [erasureBusy, setErasureBusy] = useState(false);
  const [erasureError, setErasureError] = useState<string | null>(null);
  const [erasureDone, setErasureDone] = useState<{ due_at: string; message: string } | null>(null);
  const [confirmEraseCheck, setConfirmEraseCheck] = useState(false);

  useEffect(() => {
    if (!myId) return;
    let active = true;
    void apiGet<Row>(`/api/profile/${encodeURIComponent(myId)}`).then(({ ok, data }) => {
      if (!active || !ok || !data?.profile) return;
      const status = String(data.profile.status || "").toLowerCase();
      // Three states, not two. A brand-new member is "pending", and telling them their
      // profile is hidden says they hid it themselves and offers an undo that cannot
      // work. Every new account lands here, so it is the first thing a member reads
      // about their own account.
      // One derivation, shared with the digest line and the controls, so the
      // badge cannot say one thing and the rest of the page another.
      const state = memberVisibility(data.profile);
      setVisibility(state);
      setPhotoDecision(memberPhotoDecision(data.profile));
      const by = String(data.profile.hidden_by || "").trim().toLowerCase();
      setHiddenBy(by === "staff" || by === "report_review" || by === "member" ? by : "");
      if (state === "rejected") {
        setRejectInfo({
          note: String(data.profile.reject_note || "").trim(),
          at: String(data.profile.rejected_at || ""),
        });
      }
      if (!tabDefaulted.current) {
        tabDefaulted.current = true;
        // Only a member who was sent here to finish the form opens on it. The marker
        // is the whole signal: never the shape of the payload, and never a guess about
        // what a member with gaps must have wanted.
        let sentToForm = false;
        try { sentToForm = new URLSearchParams(window.location.search).get("panel") === "edit"; } catch { sentToForm = false; }
        if (sentToForm) setTab("edit");
      }
    });
    return () => { active = false; };
  }, [myId]);

  const showProfileAgain = async () => {
    if (!myId || restoring) return;
    setRestoring(true);
    setVisibilityMsg(null);
    try {
      const { ok, data } = await apiPost<Row>(`/api/profile/${encodeURIComponent(myId)}/restore`, { tsap_id: myId });
      if (ok && data?.success) {
        const pending = data.profile_visibility === "pending_review";
        setVisibility(pending ? "pending" : "visible");
        setVisibilityMsg({ ok: true, text: apiDisplayMessage(data, te, pending
          ? (te ? "మీ ప్రొఫైల్ మళ్లీ రివ్యూ క్యూలో ఉంది." : "Your profile is back in the review queue.")
          : (te ? "మీ ప్రొఫైల్ మళ్లీ కనిపిస్తుంది." : "Your profile is visible again.")) });
      } else {
        setVisibilityMsg({ ok: false, text: apiDisplayMessage(data, te, te ? "ప్రొఫైల్‌ను మళ్లీ చూపించలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "The profile could not be shown again. Please retry.") });
      }
    } catch {
      setVisibilityMsg({ ok: false, text: te ? "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి." : "Network problem. Please retry." });
    } finally {
      setRestoring(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (!myId || !confirmDeleteCheck) return;
    setDeleting(true);
    try {
      const res = await fetch("/api/user/delete-account", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({
          tsap_id: myId,
          // The route refuses an absent intent rather than guessing, so the close says which
          // action it is: this screen hides the profile, it does not erase the account.
          intent: "hide",
          reason: deleteReason,
          partner_name: partnerName,
          partner_id: partnerId,
          feedback: deleteFeedback,
        }),
      });
      const data = await readApiJson(res);
      if (res.ok && data.success) {
        setDeleteSuccessResult({
          congratulations: !!data.congratulations,
          message: apiDisplayMessage(data, te, te ? "మీ ప్రొఫైల్ ఆపేశాం." : "Your profile has been hidden."),
        });
        // The server has already taken the profile out of public search, so the
        // badge and the "show profile again" control have to follow the response
        // now instead of waiting for the next page load. Before this, the member
        // was told the profile was still visible and the undo control was hidden
        // until they reloaded, which invites a second, pointless hide.
        setVisibility(data.profile_visibility === "pending_review" ? "pending" : data.profile_visibility === "visible" ? "visible" : "hidden");
        localStorage.removeItem("tsap_id");
        localStorage.removeItem("tsap_token");
        localStorage.removeItem("tsap_last_id");
      } else {
        alert(apiDisplayMessage(data, te, te ? "ప్రొఫైల్‌ను దాచలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "The profile could not be hidden. Please try again."));
      }
    } catch {
      alert(te ? "నెట్‌వర్క్ సమస్య ఏర్పడింది. ప్లీజ్ మళ్లీ ప్రయత్నించండి." : "A network error occurred. Please try again.");
    } finally {
      setDeleting(false);
    }
  };

  const openEraseModal = async () => {
    if (!myId) return;
    setShowEraseModal(true);
    setErasureError(null);
    setErasureDone(null);
    setConfirmEraseCheck(false);
    setErasureLoading(true);
    try {
      const res = await fetch(`/api/user/erasure-preview?tsap_id=${encodeURIComponent(myId)}`, {
        headers: authHeaders(),
      });
      const data = await readApiJson(res);
      if (res.ok && data.success) {
        setErasurePreview(data);
      } else {
        setErasureError(apiDisplayMessage(data, te, te
          ? "తొలగింపు వివరాలు తెచ్చుకోలేకపోయాం. మళ్లీ ప్రయత్నించండి."
          : "The deletion details could not be loaded. Please try again."));
      }
    } catch {
      setErasureError(te ? "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి." : "Network problem. Please try again.");
    } finally {
      setErasureLoading(false);
    }
  };

  const handleEraseAccount = async () => {
    if (!myId || !confirmEraseCheck) return;
    setErasureBusy(true);
    setErasureError(null);
    try {
      const res = await fetch("/api/user/delete-account", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ tsap_id: myId, intent: "delete", reason: deleteReason }),
      });
      const data = await readApiJson(res);
      if (res.ok && data.success) {
        const due = String(data?.erasure?.due_at || "");
        setErasureDone({
          due_at: due,
          message: apiDisplayMessage(data, te, te
            ? "ఖాతా మూసివేయబడింది. తొలగింపు తేది పైన ఉంది."
            : "The account is closed. The erasure date is above."),
        });
        setVisibility("hidden");
        localStorage.removeItem("tsap_id");
        localStorage.removeItem("tsap_token");
        localStorage.removeItem("tsap_last_id");
      } else {
        setErasureError(apiDisplayMessage(data, te, te
          ? "తొలగింపు మొదలు పెట్టలేకపోయాం. ఏమీ మార్చలేదు."
          : "The deletion could not be started. Nothing was changed."));
      }
    } catch {
      setErasureError(te ? "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి." : "Network problem. Please try again.");
    } finally {
      setErasureBusy(false);
    }
  };

  // A stored profile ID is not a session. Before this, a stale ID in the browser
  // made the account page render its signed-in header and an error about "your
  // latest changes", which reads as somebody's account. Ask for the login instead.
  // A signed-out caller was served the member toolbar in the HTML: "Hide profile" /
  // "ప్రొఫైల్ దాచు" was in the bytes at both widths in both locales, drawn and enabled, and
  // hydration removed it about 0.7s later. A visitor with JavaScript off kept a control that
  // does nothing, and a slow phone showed it and then took it away. Nothing member-only may be
  // rendered before the session is known, so the unresolved state gets the page's own heading
  // and nothing else.
  if (!sessionReady) return (
    <div className="mv-account-workspace mx-auto max-w-5xl px-4 py-5">
      <h1 className="mb-4 text-[28px] font-bold leading-[1.6] text-[#65132e]">
        {te ? "మీ ఖాతా" : "Your account"}
      </h1>
      {/* A heading and nothing under it is not a page. This branch is what a
          crawler and a visitor with JavaScript off receive, and it used to be
          the heading alone: no prompt, no explanation, a blank card under a
          title. AuthGate carries no member data, so rendering it here keeps the
          bytes free of every member control while still telling the person
          arriving without a session what to do. */}
      <AuthGate
        title={te ? "మీ ప్రొఫైల్ చూడటానికి లాగిన్ అవ్వండి" : "Login to view your profile"}
        note={te
          ? "మీ ప్రొఫైల్ వివరాలు చూడటానికి లేదా ఎడిట్ చేయడానికి ఫోన్ నంబర్ మరియు పాస్‌వర్డ్‌తో లాగిన్ అవ్వండి — ఈ లాగిన్‌కు SMS/WhatsApp OTP ఉపయోగించబడదు."
          : "Sign in with your phone number and password to view or edit your profile. This login does not use SMS/WhatsApp OTP."}
      />
    </div>
  );

  if (!sessionAuthenticated) return (
    <div className="mv-account-workspace mx-auto max-w-5xl px-4 py-5">
      {/* The gate card's own title is a paragraph, so this branch served the
          page with no heading at all: nothing for a screen reader to navigate
          by, while the document title still promised an account page. Every
          other gated page names itself with an h1 above the same card. */}
      <h1 className="mb-4 text-[28px] font-bold leading-[1.6] text-[#65132e]">
        {te ? "మీ ఖాతా" : "Your account"}
      </h1>
      <AuthGate
        title={te ? "మీ ప్రొఫైల్ చూడటానికి లాగిన్ అవ్వండి" : "Login to view your profile"}
        note={te
          ? "మీ ప్రొఫైల్ వివరాలు చూడటానికి లేదా ఎడిట్ చేయడానికి ఫోన్ నంబర్ మరియు పాస్‌వర్డ్‌తో లాగిన్ అవ్వండి — ఈ లాగిన్‌కు SMS/WhatsApp OTP ఉపయోగించబడదు."
          : "Sign in with your phone number and password to view or edit your profile. This login does not use SMS/WhatsApp OTP."}
      />
    </div>
  );

  return (
    <div className="mv-account-workspace mx-auto max-w-5xl px-4 py-5">
      <Tilt3D />
      <SceneStage
        step="05"
        eyebrow={te ? "మన వివాహ · నా ఖాతా" : "MANA VIVAHA · MY ACCOUNT"}
        title={te ? "మీ ఖాతా, మీ నిర్ణయాలు." : "Your account, your choices."}
        lead={te ? "ప్రొఫైల్, అభిరుచులు, గోప్యత ఒకేచోట." : "Profile, preferences and privacy, in one place."}
      />
      <NotificationPrefs />
      {/* Account identity and existing account actions. */}
      <div className="mv-toolbar flex flex-col gap-2 border-b border-gold/30 pb-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          {/* The section name already lives in the intro band above, so the
              toolbar only carries the account's own identifier. */}
          {myId && sessionAuthenticated ? (
            <p className="font-mono text-xs font-bold text-slate-500">
              {te ? "మీ ID" : "Your ID"}: {myId}
            </p>
          ) : (
            <p className="text-[11px] font-extrabold uppercase tracking-[0.14em] text-[#8A6A1F]">
              {te ? "నా ఖాతా" : "My account"}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 sm:justify-end">
          {visibility !== "unknown" && (
            <span
              className={`inline-flex min-h-11 items-center gap-1.5 rounded-full border px-3 text-[11px] font-bold ${
                visibility === "hidden"
                  ? "border-amber-300 bg-amber-50 text-amber-900"
                  : visibility === "pending"
                    ? "border-sky-300 bg-sky-50 text-sky-900"
                    : visibility === "rejected"
                      ? "border-rose-300 bg-rose-50 text-rose-900"
                      : "border-emerald-300 bg-emerald-50 text-emerald-900"
              }`}
            >
              {visibility === "hidden" || visibility === "rejected" ? <EyeOff aria-hidden="true" className="h-4 w-4 shrink-0" /> : visibility === "pending" ? <Orbit aria-hidden="true" className="h-4 w-4 shrink-0" /> : <Eye aria-hidden="true" className="h-4 w-4 shrink-0" />}
              {visibility === "hidden"
                ? (te ? "ప్రొఫైల్ దాచబడింది" : "Profile hidden from search")
                : visibility === "pending"
                  ? (te ? "ప్రొఫైల్ ఆమోదం కోసం వేచి ఉంది" : "Profile is waiting for approval")
                  : visibility === "rejected"
                    ? (te ? "ప్రొఫైల్ కనిపించదు" : "Profile not visible")
                    : (te ? "ప్రొఫైల్ వెతుకుడులో కనిపిస్తోంది" : "Profile visible in search")}
            </span>
          )}
          {visibility === "rejected" && (
            <div className="w-full rounded-2xl border border-rose-200 bg-rose-50 p-3 text-[12px] text-rose-900">
              <div className="font-bold">
                {te ? "మీ ప్రొఫైల్ ఎందుకు కనిపించడం లేదు" : "Why your profile is not visible"}
              </div>
              {rejectInfo?.note ? (
                <p className="mt-1 whitespace-pre-wrap break-words">{rejectInfo.note}</p>
              ) : null}
              {rejectInfo?.at ? (
                <p className="mt-1 text-[11px] text-rose-800/80">
                  {new Date(rejectInfo.at).toLocaleDateString(te ? "te-IN" : "en-IN", {
                    day: "2-digit", month: "long", year: "numeric",
                  })}
                </p>
              ) : null}
            </div>
          )}
          {/* A photo decision is a decision the member has already been given: staff wrote
              it, and the only screen that showed it was the photo card inside the edit tab,
              so a rejected member waited on an answer they could not see. It belongs beside
              the profile decision above, on the same profile read - no new channel, no
              notification, no key, and it works with WhatsApp and Telegram off. */}
          {photoDecision?.state === "rejected" && (
            <div className="w-full rounded-2xl border border-rose-200 bg-rose-50 p-3 text-[12px] text-rose-900">
              <div className="font-bold">
                {te ? "మరో ఫోటో అవసరం" : "Please choose another photo"}
              </div>
              {(te ? photoDecision.noteTe : photoDecision.noteEn) ? (
                <p className="mt-1 whitespace-pre-wrap break-words">{te ? photoDecision.noteTe : photoDecision.noteEn}</p>
              ) : null}
              {photoDecision.at ? (
                <p className="mt-1 text-[11px] text-rose-800/80">
                  {new Date(photoDecision.at).toLocaleDateString(te ? "te-IN" : "en-IN", {
                    day: "2-digit", month: "long", year: "numeric",
                  })}
                </p>
              ) : null}
              <button
                type="button"
                onClick={openPhotoSection}
                className="mt-2 inline-flex min-h-11 items-center rounded-xl border border-rose-300 bg-white px-3 text-xs font-bold text-rose-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-700 focus-visible:ring-offset-2"
              >
                {te ? "మరో ఫోటో అప్‌లోడ్ చేయండి" : "Upload another photo"}
              </button>
            </div>
          )}
          {visibility === "hidden" && (hiddenBy === "staff" || hiddenBy === "report_review") && (
            // The Telugu below is everyday Telugu written for this notice, not a
            // transliteration, and it waits on the same native-speaker check as the
            // rest of the member-facing copy. Short and non-accusatory: the member may
            // be entirely innocent and is certainly uninformed. It promises no button,
            // because a hold is not the member's to lift - the restore route refuses the
            // same field this notice branches on.
            <div className="w-full rounded-2xl border border-amber-200 bg-amber-50 p-3 text-[12px] text-amber-900">
              <div className="font-bold">
                {te ? "మీ ప్రొఫైల్ ఎందుకు దాచబడింది" : "Why your profile is hidden"}
              </div>
              <p className="mt-1">
                {hiddenBy === "staff"
                  ? (te ? "సైట్ టీమ్ మీ ప్రొఫైల్‌ను వెతుకుడు నుంచి దాచింది. టీమ్ రివ్యూ చేసే వరకు అది దాచబడి ఉంటుంది. సపోర్ట్ టికెట్ తెరిస్తే వారు మీతో కలిసి చూస్తారు."
                        : "The site team has hidden your profile from search. It stays hidden until the team reviews it. Open a support ticket and they will look at it with you.")
                  : (te ? "మీ ప్రొఫైల్ గురించి వచ్చిన ఫిర్యాదు రివ్యూ జరుగుతోంది, అందుకే అది వెతుకుడులో కనిపించదు. ఆ రివ్యూ పూర్తయ్యే వరకు అది దాచబడి ఉంటుంది. ఏమైనా చెప్పాలంటే సపోర్ట్ టికెట్ తెరవండి."
                        : "A report about your profile is being reviewed, so it is not in search. It stays hidden until that review finishes. Open a support ticket if you want to add anything.")}
              </p>
            </div>
          )}
          {visibility === "hidden" && hiddenBy !== "staff" && hiddenBy !== "report_review" && (
            <button type="button"
              onClick={() => { void showProfileAgain(); }}
              disabled={restoring}
              className="pill min-h-11 whitespace-nowrap px-3.5 text-xs font-bold disabled:opacity-50"
            >
              <Eye aria-hidden="true" className="h-4 w-4 shrink-0" />
              <span>{restoring ? (te ? "మళ్లీ చూపిస్తోంది…" : "Showing again…") : (te ? "ప్రొఫైల్ మళ్లీ చూపించు" : "Show profile again")}</span>
            </button>
          )}
          {visibility !== "rejected" && (
          <button type="button"
            onClick={() => setShowDeleteModal(true)}
            className="pill pill--quiet min-h-11 whitespace-nowrap px-3.5 text-xs"
            title={te ? "వివాహం కుదిరింది / ప్రొఫైల్‌ను పబ్లిక్ వెతుకుడు నుంచి దాచండి" : "Mark as married or hide the profile from public search"}
          >
            <Heart aria-hidden="true" className="h-4 w-4 shrink-0" />
            <span>
              {visibility === "pending"
                ? (te ? "రివ్యూ నుంచి తీసుకోండి" : "Withdraw from review")
                : (te ? "ప్రొఫైల్ దాచు" : "Hide profile")}
            </span>
          </button>
          )}
          <Link href="/referral" className="pill pill--on-gold min-h-11 whitespace-nowrap px-3.5 text-xs font-black">
            <Handshake aria-hidden="true" className="h-4 w-4 shrink-0" />
            <span>{te ? "రెఫరల్ & ₹50" : "Referrals & ₹50"}</span>
          </Link>
        </div>
      </div>

      {visibilityMsg && (
        <p role={visibilityMsg.ok ? "status" : "alert"} className={`mt-2 rounded-xl border p-3 text-xs font-semibold ${visibilityMsg.ok ? "border-emerald-300 bg-emerald-50 text-emerald-900" : "border-amber-300 bg-amber-50 text-amber-900"}`}>
          {visibilityMsg.text}
        </p>
      )}

      {/* The member's own answer about the community channel, beside the
          hide-from-search control: the privacy page promises this can be
          stopped, and this is the control that flag was always waiting for. */}
      <CommunityChannelSharing />

      {myId ? (
        <>
          {/* What changed for this member since they last opened the page. */}
          <div className="mt-4">
            <VisitDigest myId={myId} />
          </div>
          <ReferralHighlightStrip myId={myId} />
          <section className="account-sections" aria-label={te ? "ఖాతా విభాగాలు" : "Account sections"}>
            <nav className="account-primary-nav" aria-label={te ? "ముఖ్యమైన ఖాతా ఎంపికలు" : "Main account controls"}>
              {TABS.filter(([v]) => ["preferences", "edit", "family", "ledger", "privacy", "devices", "support"].includes(v)).map(([v, en, t]) => (
                <button type="button" key={v} onClick={() => setTab(v)} aria-current={tab === v ? "page" : undefined} aria-controls="account-task-panel" className={tab === v ? "account-section is-active" : "account-section"}>
                  <AccountTabLabel tab={v}>{te ? t : en}</AccountTabLabel>
                </button>
              ))}
            </nav>
            <details className="account-secondary-nav">
              <summary>{te ? "మరిన్ని ఖాతా సాధనాలు" : "More account tools"}</summary>
              <nav aria-label={te ? "ఇతర ఖాతా ఎంపికలు" : "Other account controls"}>
                {TABS.filter(([v]) => !["preferences", "edit", "family", "ledger", "privacy", "devices", "support"].includes(v)).map(([v, en, t]) => (
                  <button type="button" key={v} onClick={() => setTab(v)} aria-current={tab === v ? "page" : undefined} aria-controls="account-task-panel" className={tab === v ? "account-section is-active" : "account-section"}>
                    <AccountTabLabel tab={v}>{te ? t : en}</AccountTabLabel>
                  </button>
                ))}
              </nav>
            </details>
          </section>

          <div id="account-task-panel" className="mt-5 mv-panel" key={tab}>
            {tab === "preferences" && <PartnerPreferencesPanel myId={myId} />}
            {tab === "edit" && <EditProfilePanel key={myId} myId={myId} />}
            {(tab === "family" || tab === "ledger" || tab === "privacy" || tab === "support") && (
              <MemberEcosystemHub key={`${myId}:${tab}`} myId={myId} section={tab} />
            )}
            {tab === "devices" && <Phase2MemberWorkspace key={`${myId}:devices`} myId={myId} mode="security_links" />}
            {tab === "streak" && <StreakPanel key={myId} myId={myId} />}
            {tab === "unlocks" && <UnlocksPanel key={myId} myId={myId} />}
            {tab === "boost" && <BoostPanel myId={myId} />}
            {tab === "voice" && <VoicePanel myId={myId} />}
            {tab === "jathakam" && <JathakamPanel key={myId} myId={myId} />}
            {tab === "share" && <SharePanel />}
            {tab === "alerts" && <Phase2MemberWorkspace key={`${myId}:alerts`} myId={myId} mode="alerts" />}
          </div>
          <RecoveryEmailPrompt myId={myId} te={te} onOpenEmail={() => setTab("privacy")} />
          {/* Outside #account-task-panel: its own load/error state must not leak into the task panel's. */}
          {tab === "privacy" && <AccountEmailPanel key={`${myId}:email`} myId={myId} />}

          <details className="account-activity">
            <summary>{te ? "మీ ఖాతా కార్యకలాపాలు, సజెషన్‌లు" : "Your account activity and suggestions"}</summary>
          {/*  Smart Match Assistant — daily personalized briefing (top of dashboard) */}
          <div className="mt-4">
            <MatchAssistant />
          </div>

          {/*  Story nudge — only when the member's own record justifies it */}
          <div className="mt-4">
            <StoryNudge />
          </div>

          {/*  WAVE 43 — this account's own activity (never a forecast) */}
          <div className="mt-4">
            <MemberActivity tsapId={myId} />
          </div>

          </details>

          {/* Account Deletion Footer Trigger */}
          <div className="mt-12 pt-6 border-t border-slate-200 text-center space-y-2">
            <p className="text-xs text-slate-500 font-medium">
              {te ? "మీకు వివాహం నిశ్చయమైందా లేదా ప్రొఫైల్‌ను పబ్లిక్ వెతుకుడు నుంచి దాచాలనుకుంటున్నారా?" : "Are you getting married, or would you like to hide your profile from public search?"}
            </p>
            {visibility === "visible" && (
            <button type="button"
              onClick={() => setShowDeleteModal(true)}
              className="px-4 py-2 rounded-xl text-xs font-bold text-slate-500 hover:text-rose-700 hover:bg-rose-50 border border-slate-200 hover:border-rose-200 transition inline-flex items-center gap-1.5"
            >
              <span className="inline-flex items-center gap-1"><Heart aria-hidden="true" className="h-4 w-4 shrink-0" />{te ? "వివాహం నిశ్చయమైంది" : "I am getting married"}</span>
              <span>•</span>
              <span className="inline-flex items-center gap-1"><EyeOff aria-hidden="true" className="h-4 w-4 shrink-0" />{te ? "ప్రొఫైల్‌ను పబ్లిక్ వెతుకుడు నుంచి దాచండి" : "Hide profile from public search"}</span>
            </button>
            )}
          </div>
        </>
      ) : (
        <div className="mt-6">
          <AuthGate
            title={te ? "మీ ప్రొఫైల్ చూడటానికి లాగిన్ అవ్వండి" : "Login to view your profile"}
            note={te
              ? "మీ ప్రొఫైల్ వివరాలు చూడటానికి లేదా ఎడిట్ చేయడానికి ఫోన్ నంబర్ మరియు పాస్‌వర్డ్‌తో లాగిన్ అవ్వండి — ఈ లాగిన్‌కు SMS/WhatsApp OTP ఉపయోగించబడదు."
              : "Sign in with your phone number and password to view or edit your profile — no SMS/WhatsApp OTP is required."}
          />
        </div>
      )}

      {/*  ACCOUNT DELETION & MARRIAGE FIXED MODAL */}
      {showDeleteModal && typeof document !== "undefined" && createPortal(
        <div className="fixed inset-0 z-[110] bg-black/65 backdrop-blur-xs flex items-center justify-center p-4">
          <div role="dialog" aria-modal="true" aria-labelledby="profile-visibility-title" className="max-h-[90dvh] overflow-y-auto bg-white rounded-3xl max-w-lg w-full p-6 shadow-2xl border-2 border-gold/40 space-y-4 animate-in fade-in zoom-in duration-200">
            {deleteSuccessResult ? (
              <div className="text-center py-6 space-y-4">
                <div className="text-5xl animate-bounce">
                  <Heart aria-hidden="true" className="mx-auto h-12 w-12" />
                </div>
                <h3 id="profile-visibility-title" className="text-xl font-black text-[#7A0C2E]">
                  {deleteSuccessResult.congratulations ? (te ? "హృదయపూర్వక శుభాకాంక్షలు!" : "Congratulations on your wedding!") : (te ? "ప్రొఫైల్ పబ్లిక్ వెతుకుడు నుంచి దాచాం" : "Profile hidden from public search")}
                </h3>
                <p className="text-xs text-slate-700 leading-relaxed max-w-md mx-auto">
                  {deleteSuccessResult.message}
                </p>
                <div className="pt-2">
                  <Link
                    href="/"
                    className="inline-block px-6 py-2.5 rounded-2xl maroon-gradient text-white font-extrabold text-xs shadow-md hover:brightness-110 transition"
                  >
                    {te ? "హోమ్‌పేజీకి వెళ్లండి" : "Go home"}
                  </Link>
                </div>
              </div>
            ) : (
              <>
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    <span className="text-2xl"><Heart aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span>
                    <div>
                      <h3 id="profile-visibility-title" className="font-black text-navy text-base">{te ? "ప్రొఫైల్ దృశ్యమానత / వివాహ స్టేటస్" : "Profile visibility / marriage status"}</h3>
                      <p className="text-xs text-slate-500 font-mono">ID: {myId}</p>
                    </div>
                  </div>
                  <button type="button"
                    aria-label={te ? "క్లోజ్ చేయండి" : "Close"}
                    onClick={() => setShowDeleteModal(false)}
                    className="w-11 h-11 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center font-bold"
                  >
                    ✕
                  </button>
                </div>

                <div className="space-y-2">
                  <label className="text-xs font-bold text-slate-700 block">
                    {te ? "ప్రొఫైల్‌ను పబ్లిక్ వెతుకుడు నుంచి దాచడానికి కారణాన్ని ఎంచుకోండి:" : "Choose why you want to hide your profile from public search:"}
                  </label>

                  <div className="space-y-2 text-xs">
                    {[
                      {
                        id: "married_via_manavivaha",
                        label: "మన వివాహ (Mana Vivaha) ద్వారా సంబంధం కుదిరింది!",
                        labelEn: "I found my match through Mana Vivaha",
                        desc: "మాకు వివాహం నిశ్చయమైంది • శుభాకాంక్షలు & సంతోషం",
                        descEn: "We are getting married • Best wishes and happiness",
                        badge: "Success Story",
                      },
                      {
                        id: "married_elsewhere",
                        label: "బయట ఇతర మార్గాల్లో వివాహం కుదిరింది",
                        labelEn: "I found a match elsewhere",
                        desc: "కుటుంబ సభ్యులు లేదా ఇతర మార్గాల ద్వారా సంబంధం ఖాయమైంది",
                        descEn: "The match was arranged by family or another source",
                      },
                      {
                        id: "pausing_search",
                        label: "ప్రస్తుతానికి సంబంధాల అన్వేషణ తాత్కాలికంగా ఆపాము",
                        labelEn: "I am pausing my search for now",
                        desc: "తరువాత ఎప్పుడైనా మళ్లీ వెతుకుతాము",
                        descEn: "I may resume my search later",
                      },
                      {
                        id: "privacy_other",
                        label: "వ్యక్తిగత గోప్యత లేదా ఇతర కారణాలు",
                        labelEn: "Privacy or another reason",
                        desc: "ప్రస్తుతం ప్రొఫైల్ తొలగించాలనుకుంటున్నాం",
                        descEn: "I want to hide my profile for now",
                      },
                    ].map((opt) => (
                      <label
                        key={opt.id}
                        className={`block p-3 rounded-2xl border cursor-pointer transition ${
                          deleteReason === opt.id
                            ? "bg-amber-50/70 border-maroon/60 ring-1 ring-maroon/30 shadow-xs"
                            : "border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        <div className="flex items-start gap-2.5">
                          <input
                            type="radio"
                            name="deleteReason"
                            value={opt.id}
                            checked={deleteReason === opt.id}
                            onChange={(e) => setDeleteReason(e.target.value)}
                            className="mt-0.5 accent-[#7A0C2E]"
                          />
                          <div className="space-y-0.5 flex-1">
                            <div className="font-bold text-slate-900 flex items-center justify-between">
                              <span>{te ? opt.label : opt.labelEn}</span>
                              {opt.badge && (
                                <span className="px-2 py-0.5 bg-emerald-100 text-emerald-800 text-[10px] font-black rounded-md">
                                  {opt.badge}
                                </span>
                              )}
                            </div>
                            <p className="text-[11px] text-slate-500">{te ? opt.desc : opt.descEn}</p>
                          </div>
                        </div>
                      </label>
                    ))}
                  </div>
                </div>

                {/* If married via Mana Vivaha: Congratulations & Partner details */}
                {deleteReason === "married_via_manavivaha" && (
                  <div className="bg-emerald-50 rounded-2xl p-3.5 border border-emerald-200 space-y-2 text-xs">
                    <div className="font-black text-emerald-900 flex items-center gap-1.5">
                      <Heart aria-hidden="true" className="h-5 w-5 shrink-0" />
                      <span>{te ? "మన వివాహ కుటుంబం తరఫున హృదయపూర్వక శుభాకాంక్షలు!" : "Warm congratulations from the Mana Vivaha community!"}</span>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
                      <div>
                        <label className="text-[10px] font-bold text-slate-600 block mb-0.5">{te ? "పార్ట్‌నర్ పేరు (ఐచ్ఛికం)" : "Partner name (optional)"}:</label>
                        <input aria-label={te ? "పార్ట్‌నర్ పేరు" : "Partner name"}
                          type="text"
                          value={partnerName}
                          onChange={(e) => setPartnerName(e.target.value)}
                          placeholder={te ? "పార్ట్‌నర్ పేరు" : "Partner name"}
                          className="w-full px-2.5 py-1.5 bg-white border border-slate-300 rounded-xl text-xs font-medium focus:border-emerald-600 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="text-[10px] font-bold text-slate-600 block mb-0.5">{te ? "పార్ట్‌నర్ ప్రొఫైల్ ID (ఐచ్ఛికం)" : "Partner profile ID (optional)"}:</label>
                        <input aria-label="Profile ID"
                          type="text"
                          value={partnerId}
                          onChange={(e) => setPartnerId(e.target.value)}
                          placeholder="Profile ID"
                          className="w-full px-2.5 py-1.5 bg-white border border-slate-300 rounded-xl text-xs font-mono font-medium focus:border-emerald-600 focus:outline-none"
                        />
                      </div>
                    </div>
                  </div>
                )}

                {/* Feedback notes */}
                <div>
                  <label className="text-[11px] font-bold text-slate-600 block mb-1">
                    {te ? "మీ అనుభవం లేదా అభిప్రాయం (ఐచ్ఛికం):" : "Your feedback or review (optional):"}
                  </label>
                  <textarea aria-label={te ? "మన వివాహ సేవలు మీకు ఎలా అనిపించాయి? ఇతర వధూవరులకు మెసేజ్ ఇవ్వండి…" : "How was your experience with Mana Vivaha? Share a note with other members…"}
                    rows={2}
                    value={deleteFeedback}
                    onChange={(e) => setDeleteFeedback(e.target.value)}
                    placeholder={te ? "మన వివాహ సేవలు మీకు ఎలా అనిపించాయి? ఇతర వధూవరులకు మెసేజ్ ఇవ్వండి…" : "How was your experience with Mana Vivaha? Share a note with other members…"}
                    className="w-full p-2.5 border border-slate-300 rounded-xl text-xs focus:border-maroon focus:outline-none"
                  />
                </div>

                <p className="text-xs leading-relaxed text-slate-600">
                  {te ? "మీ వివరాలు ఇతరులకు వెతుకుడులో కనిపించవు. అంగీకరించిన రిక్వెస్ట్‌ల ద్వారా యాప్‌లో ఇచ్చిన సంప్రదింపు అనుమతి రద్దు అవుతుంది. సేవ్ చేసిన వివరాలు, చెల్లింపు వివరాలు, చెక్ రికార్డులు, పాత రికార్డులు డిలీట్ అవ్వవు. యాప్ వెలుపల సేవ్ చేసిన కాపీలు మిగలవచ్చు. డేటాను పూర్తిగా తొలగించాలంటే ఈ పేజీలోనే " : "This hides the profile from public search and revokes in-app contact access through accepted requests. Stored, payment, audit, and archive records are not erased, and copies saved outside the app may remain. To erase the data itself, use "}
                  <b>{te ? "నా ఖాతాను తొలగించండి" : "Delete my account"}</b>{te ? " వాడండి." : " on this page."}
                </p>
                {/* Hiding also changes what the OTHER member's inbox shows. Say it
                    here, before the button: a member must not learn it afterwards. */}
                <p className="text-xs leading-relaxed text-slate-600">
                  {te
                    ? "మీరు దాచిన తర్వాత, ఎవరూ స్పందించని requests లో మీ ప్రొఫైల్ \"ఇప్పుడు అందుబాటులో లేదు\" అని కనిపిస్తుంది, ఆ note కూడా తీసేస్తాం. ఎవరైనా ఇప్పటికే అంగీకరించిన request మాత్రం యథాతథంగా ఉంటుంది."
                    : "Requests nobody answered will show your profile as no longer available, and your note on them is withdrawn. A request another member already accepted stays as it is."}
                </p>
                {/* Say the permanent part before the member commits, as a CONDITION:
                    a member who has accepted nothing must not be told they are losing
                    something. */}
                <p className="text-xs font-semibold leading-relaxed text-rose-900 bg-rose-50 border border-rose-200 rounded-2xl p-3">
                  {te
                    ? "మీరు ఏదైనా సంప్రదింపును ఆమోదించి ఉంటే, అది ఇక శాశ్వతంగా ముగుస్తుంది. తరువాత ప్రొఫైల్ మళ్లీ చూపించినా ఆ సంబంధాలు తిరిగి రావు."
                    : "If you have accepted a contact, it ends here for good. Showing your profile again later will not bring those connections back."}
                </p>

                {/* Confirmation Checkbox */}
                <div className="bg-rose-50/70 p-3 rounded-2xl border border-rose-200 text-xs text-rose-950 flex items-start gap-2">
                  <input
                    type="checkbox"
                    id="confirmDelete"
                    checked={confirmDeleteCheck}
                    onChange={(e) => setConfirmDeleteCheck(e.target.checked)}
                    className="mt-0.5 h-5 w-5 shrink-0 accent-rose-700 cursor-pointer"
                  />
                  <label htmlFor="confirmDelete" className="cursor-pointer font-medium leading-relaxed">
                    {te ? "నా ప్రొఫైల్‌ను పబ్లిక్ వెతుకుడు నుంచి దాచడానికి ఒప్పుకుంటున్నాను. అంగీకరించిన రిక్వెస్ట్‌ల ద్వారా యాప్‌లో ఇచ్చిన సంప్రదింపు యాక్సెస్ రద్దు అవుతుంది. సేవ్ చేసిన రికార్డులు డిలీట్ అవ్వవు." : "I agree to hide my profile from public search and revoke in-app contact access through accepted requests. This does not erase stored records."}
                  </label>
                </div>

                {/* Action Buttons */}
                <div className="flex gap-2 pt-2 border-t border-slate-100">
                  <button
                    type="button"
                    onClick={() => setShowDeleteModal(false)}
                    className="flex-1 py-2.5 rounded-2xl border border-slate-300 font-bold text-xs text-slate-600 hover:bg-slate-100 transition"
                  >
                    {te ? "ప్రొఫైల్ అలాగే ఉంచండి" : "Keep profile"}
                  </button>
                  <button
                    type="button"
                    disabled={!confirmDeleteCheck || deleting}
                    onClick={handleDeleteAccount}
                    className="flex-1 py-2.5 rounded-2xl bg-rose-700 hover:bg-rose-800 text-white font-extrabold text-xs shadow-md transition disabled:opacity-50"
                  >
                    {deleting ? (te ? "ప్రొఫైల్ దాచబడుతోంది…" : "Hiding profile…") : te ? "ప్రొఫైల్‌ను పబ్లిక్ వెతుకుడు నుంచి దాచండి" : "Hide profile from public search"}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>, document.body
      )}
      {/* ERASURE LIVES IN THE COMPONENT THAT OWNS ITS STATE. The card and the
          dialog were pasted into PartnerPreferencesPanel, where none of the state
          they read exists. They render here, under the hide control, which is the
          only place a member decides between hiding and erasing. */}
            {/* Erasure is a different act with a different outcome. It gets its own
                control, its own words and its own confirmation, never the hide
                modal: a member who means "hide" must not erase, and the reverse. */}
            {erasureSelfService === true && (
            <div className="mt-4 rounded-2xl border border-rose-200 bg-rose-50/50 p-4 text-left">
              <p className="text-xs font-bold text-rose-900">
                {te ? "మీ ఖాతా, మీ డేటా శాశ్వతంగా తొలగించాలా?" : "Want your account and data erased for good?"}
              </p>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-700">
                {te
                  ? "మీ పేరు, ఫోన్, ఇమెయిల్, పాస్‌వర్డ్, ప్రొఫైల్ వివరాలన్నీ, మీరు అప్‌లోడ్ చేసిన ఫోటోలు, ఫైళ్లు, registration draft, verification పత్రాలు, మరియు interest notes తొలగించబడతాయి. మీరు ఒప్పుకున్న 14 రోజుల తర్వాత ఇది జరుగుతుంది; ఆ ఖచ్చితమైన తేదిని ముందే చూపిస్తాం, అప్పటి వరకు sign in చేసి తిరిగి పొందవచ్చు."
                  : "Your name, phone, email, password, every profile detail, the photographs and files you uploaded, the registration draft, verification documents and your interest notes are erased. It runs 14 days after you confirm, and we show you that exact date first; until then you can sign in and take the account back."}
              </p>
              <p className="mt-2 text-[11px] font-bold text-slate-800">
                {te ? "మిగిలేది, ఎందుకు:" : "What stays, and why:"}
              </p>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] leading-relaxed text-slate-700">
                <li>{te ? "చట్టం కోసం ఉంచే payment రికార్డులు" : "Payment records, because the law requires them"}</li>
                <li>{te ? "తొలగింపు జరిగిందని చూపించడానికి ఒక audit లైన్" : "One audit line, because a deletion has to be showable"}</li>
                <li>{te ? "note తీసేసిన interest requests, ఎదుటి సభ్యుడి రికార్డ్ నిజంగా ఉండాలి" : "The interest requests with your note removed, so the other member's record stays true"}</li>
              </ul>
              <p className="mt-2 text-[11px] leading-relaxed text-slate-700">
                {te ? "ఇవి ఏవీ మిమ్మల్ని గుర్తించవు. మీ ప్రొఫైల్, మీరు ఇచ్చినదంతా పోతుంది." : "None of it identifies you. The profile itself and everything you gave us is gone."}
              </p>
              <button type="button"
                onClick={() => { void openEraseModal(); }}
                className="mt-3 min-h-11 rounded-xl border border-rose-300 bg-white px-4 py-2 text-xs font-extrabold text-rose-800 hover:bg-rose-100"
              >
                {te ? "నా ఖాతాను తొలగించండి" : "Delete my account"}
              </button>
            </div>
            )}
      {/* DELETE MY ACCOUNT — erasure, with what is erased, what is kept and the
          exact date on screen before the member can confirm. */}
      {showEraseModal && typeof document !== "undefined" && createPortal(
        <div className="fixed inset-0 z-[120] bg-black/65 backdrop-blur-xs flex items-center justify-center p-4">
          <div role="dialog" aria-modal="true" aria-labelledby="erase-title" className="max-h-[90dvh] overflow-y-auto bg-white rounded-3xl max-w-lg w-full p-6 shadow-2xl border-2 border-rose-300 space-y-4">
            <div className="flex items-start justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 id="erase-title" className="font-black text-rose-800 text-base">
                  {te ? "నా ఖాతాను తొలగించండి" : "Delete my account"}
                </h3>
                <p className="text-xs text-slate-500 font-mono">ID: {myId}</p>
              </div>
              <button type="button"
                aria-label={te ? "క్లోజ్ చేయండి" : "Close"}
                onClick={() => setShowEraseModal(false)}
                className="w-11 h-11 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-600 flex items-center justify-center font-bold"
              >✕</button>
            </div>

            {erasureDone ? (
              <div className="space-y-3">
                <p className="text-sm font-bold text-rose-900">
                  {te ? "మీ ఖాతా మూసివేయబడింది." : "Your account is closed."}
                </p>
                <p className="text-xs leading-relaxed text-slate-700">
                  {te
                    ? `మీ డేటా ${erasureDone.due_at ? erasureDeadlineDate(erasureDone.due_at, "te-IN", memberTimeZone()) : ""} నాడు (మీ సమయం ప్రకారం) శాశ్వతంగా తొలగించబడుతుంది. అప్పటి వరకు sign in చేసి ఖాతాను తిరిగి పొందవచ్చు.`
                    : `Your data is erased permanently on ${erasureDone.due_at ? erasureDeadlineDate(erasureDone.due_at, "en-IN", memberTimeZone()) : "the date shown"} (your local time). Until then you can sign in and take the account back.`}
                </p>
                <p className="text-[11px] leading-relaxed text-slate-600">{erasureDone.message}</p>
                <Link href="/" className="inline-block px-5 py-2.5 rounded-2xl maroon-gradient text-white font-extrabold text-xs shadow-md">
                  {te ? "హోమ్‌పేజీకి వెళ్లండి" : "Go home"}
                </Link>
              </div>
            ) : erasureLoading ? (
              <p className="text-xs text-slate-600">{te ? "వివరాలు తెస్తోంది…" : "Loading the details…"}</p>
            ) : (
              <>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-3">
                    <p className="text-[10px] font-black uppercase tracking-wide text-rose-800">
                      {te ? "తొలగించబడుతుంది" : "Erased"}
                    </p>
                    <ul className="mt-2 space-y-1 text-[11px] leading-relaxed text-slate-800">
                      {(erasurePreview?.erased || []).map((row: any, i: number) => (
                        <li key={`e${i}`}>{te ? row.te : row.en}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-xl border border-stone-200 bg-stone-50 p-3">
                    <p className="text-[10px] font-black uppercase tracking-wide text-stone-700">
                      {te ? "ఉంటుంది" : "Kept"}
                    </p>
                    <ul className="mt-2 space-y-1 text-[11px] leading-relaxed text-slate-800">
                      {(erasurePreview?.kept || []).map((row: any, i: number) => (
                        <li key={`k${i}`}>{te ? row.te : row.en}</li>
                      ))}
                    </ul>
                  </div>
                </div>

                <div className="rounded-xl border border-amber-300 bg-amber-50 p-3">
                  <p className="text-xs font-bold text-amber-900">
                    {te ? "తొలగింపు తేది" : "Erasure date"}:{" "}
                    {erasurePreview?.due_at ? erasureDeadlineDate(String(erasurePreview.due_at), te ? "te-IN" : "en-IN", memberTimeZone()) : "—"} {te ? "(మీ సమయం ప్రకారం)" : "(your local time)"}
                  </p>
                  <p className="mt-1 text-[11px] leading-relaxed text-slate-700">
                    {te ? erasurePreview?.note_te : erasurePreview?.note_en}
                  </p>
                  <p className="mt-1 text-[11px] leading-relaxed text-slate-700">
                    {te
                      ? `క్రెడిట్లు: ${erasurePreview?.credits ?? 0}. తొలగింపు డబ్బు రూపంలో ఇవ్వదు; ఖాతా తొలగించాక ఆ బ్యాలెన్స్ వాడలేరు.`
                      : `Credits: ${erasurePreview?.credits ?? 0}. Deleting does not pay them out in cash, and the balance cannot be used once the account is erased.`}
                  </p>
                </div>

                <div>
                  <label htmlFor="erase-reason" className="text-[11px] font-bold text-slate-600 block mb-1">
                    {te ? "కారణం (తప్పనిసరి)" : "Reason (required)"}
                  </label>
                  <select
                    id="erase-reason"
                    value={deleteReason}
                    onChange={(e) => setDeleteReason(e.target.value)}
                    className="w-full px-2.5 py-2 bg-white border border-slate-300 rounded-xl text-xs font-medium focus:border-rose-600 focus:outline-none"
                  >
                    <option value="privacy_other">{te ? "వ్యక్తిగత గోప్యత లేదా ఇతర కారణాలు" : "Privacy or another reason"}</option>
                    <option value="pausing_search">{te ? "ప్రస్తుతానికి అన్వేషణ ఆపాము" : "I am pausing my search"}</option>
                    <option value="married_elsewhere">{te ? "బయట వివాహం కుదిరింది" : "I found a match elsewhere"}</option>
                    <option value="married_via_manavivaha">{te ? "మన వివాహ ద్వారా వివాహం కుదిరింది" : "I found my match through Mana Vivaha"}</option>
                  </select>
                </div>

                <div className="bg-rose-50/70 p-3 rounded-2xl border border-rose-200 text-xs text-rose-950 flex items-start gap-2">
                  <input
                    type="checkbox"
                    id="confirmErase"
                    checked={confirmEraseCheck}
                    onChange={(e) => setConfirmEraseCheck(e.target.checked)}
                    className="mt-0.5 h-5 w-5 shrink-0 accent-rose-700 cursor-pointer"
                  />
                  <label htmlFor="confirmErase" className="cursor-pointer font-medium leading-relaxed">
                    {te
                      ? `${erasurePreview?.due_at ? erasureDeadlineDate(String(erasurePreview.due_at), "te-IN", memberTimeZone()) : "ఈ"} నాడు నా డేటా శాశ్వతంగా తొలగించబడుతుందని, తర్వాత తిరిగి పొందలేనని అర్థమైంది.`
                      : `I understand my data is erased permanently on ${erasurePreview?.due_at ? erasureDeadlineDate(String(erasurePreview.due_at), "en-IN", memberTimeZone()) : "the date shown"} and cannot be brought back after that.`}
                  </label>
                </div>

                {erasureError && (
                  <p role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-semibold text-amber-900">
                    {erasureError}
                  </p>
                )}

                <div className="flex gap-2 pt-2 border-t border-slate-100">
                  <button
                    type="button"
                    onClick={() => setShowEraseModal(false)}
                    className="flex-1 py-2.5 rounded-2xl border border-slate-300 font-bold text-xs text-slate-600 hover:bg-slate-100 transition"
                  >
                    {te ? "వద్దు, ఉంచండి" : "Keep my account"}
                  </button>
                  <button
                    type="button"
                    disabled={!confirmEraseCheck || erasureBusy || !erasurePreview}
                    onClick={() => { void handleEraseAccount(); }}
                    className="flex-1 py-2.5 rounded-2xl bg-rose-700 hover:bg-rose-800 text-white font-extrabold text-xs shadow-md transition disabled:opacity-50"
                  >
                    {erasureBusy ? (te ? "తొలగిస్తోంది…" : "Deleting…") : (te ? "Delete my account" : "Delete my account")}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>, document.body
      )}
    </div>
  );
}

function Msg({ m }: { m: { ok: boolean; text: string } | null }) {
  if (!m) return null;
  return (
    <p
      className={`mt-3 rounded-2xl border p-3 text-xs sm:text-sm font-semibold ${
        m.ok ? "border-emerald-300 bg-emerald-50 text-emerald-900" : "border-amber-300 bg-amber-50 text-amber-900"
      }`}
    >
      {m.text}
    </p>
  );
}

/* ----------------  PARTNER PREFERENCES (కోరుకునే సంబంధం) ---------------- */
function PartnerPreferencesPanel({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsgState] = useState<{ ok: boolean; text: string } | null>(null);
  // A save that finishes after a language toggle still holds the old render's closure and
  // would compose its note in the old language. Each render's setMsg drops a non-empty
  // note when the live language has moved on.
  const liveLang = useRef(lang);
  useEffect(() => { liveLang.current = lang; }, [lang]);

  /* A link from the biodata panel arrives as /me#me-<field>. The panel is a viewer,
     not a form that saves, so the link has to land on the control the member is
     meant to fill rather than at the top of a long page. */
  useEffect(() => {
    const target = String(window.location.hash || "").replace(/^#/, "");
    if (!target.startsWith("me-")) return;
    const control = document.getElementById(target);
    if (!control) return;
    control.scrollIntoView({ block: "center" });
    (control as HTMLElement).focus?.();
  }, []);
  const setMsg = useCallback((m: { ok: boolean; text: string } | null) => { if (m && lang !== liveLang.current) return; setMsgState(m); }, [lang]);
  // This note is composed at event time in whichever language was active then, and /me
  // swaps its document in place on a header toggle. Nothing can restyle the stored text,
  // so drop the transient feedback rather than leave it in the wrong language.
  useEffect(() => { setMsg(null); }, [lang, setMsg]);

  const feedbackRef = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (msg) feedbackRef.current?.scrollIntoView({ block: "center", behavior: "instant" });
  }, [msg]);

  // Preference State
  const [ageMin, setAgeMin] = useState(21);
  const [ageMax, setAgeMax] = useState(30);
  const [heightMin, setHeightMin] = useState("5'0\"");
  const [heightMax, setHeightMax] = useState("5'10\"");
  const [castes, setCastes] = useState<string[]>([]);
  const [subCastes, setSubCastes] = useState<string[]>([]);
  const [casteNoBar, setCasteNoBar] = useState(false);
  const [educations, setEducations] = useState<string[]>([]);
  const [jobs, setJobs] = useState<string[]>([]);
  const [minSalary, setMinSalary] = useState("Any");
  const [districts, setDistricts] = useState<string[]>([]);
  const [maritalStatuses, setMaritalStatuses] = useState<string[]>(["Never Married"]);
  const [diet, setDiet] = useState("Any");
  const [notes, setNotes] = useState("");

  // Filters & Counts
  const [casteSearch, setCasteSearch] = useState("");
  const [districtSearch, setDistrictSearch] = useState("");
  const [matchingCount, setMatchingCount] = useState<number>(0);
  const [previewMatches, setPreviewMatches] = useState<any[]>([]);
  const [myProfile, setMyProfile] = useState<Row | null>(null);

  const loadPreferences = useCallback(async () => {
    setLoading(true);
    setLoadError(false);
    const { ok, data } = await apiGet<Row>(`/api/profile/preferences?tsap_id=${encodeURIComponent(myId)}`);
    if (!ok || !data?.preferences) {
      setLoadError(true);
      setLoading(false);
      return;
    }
    if (ok && data?.preferences) {
      const p = data.preferences;
      setAgeMin(p.age_min || 21);
      setAgeMax(p.age_max || 30);
      setHeightMin(p.height_min ?? "5'0\"");
      setHeightMax(p.height_max ?? "5'10\"");
      setCastes(p.castes || []);
      setSubCastes(p.sub_castes || []);
      setCasteNoBar(Boolean(p.caste_no_bar));
      setEducations(p.educations || []);
      setJobs(p.jobs || []);
      setMinSalary(p.min_salary || "Any");
      setDistricts(p.districts || []);
      setMaritalStatuses(p.marital_statuses || ["Never Married"]);
      setDiet(p.diet || "Any");
      setNotes(p.notes || "");
      setMatchingCount(data.matching_count || 0);
      setPreviewMatches(data.preview_matches || []);
    }
    const profRes = await apiGet<Row>(`/api/profile/${encodeURIComponent(myId)}`);
    if (profRes.ok && profRes.data?.profile) {
      setMyProfile(profRes.data.profile);
    }
    setLoading(false);
  }, [myId]);

  useEffect(() => {
    void loadPreferences();
  }, [loadPreferences]);

  const isGroom = myProfile?.gender === "Groom" || myProfile?.gender === "Male" || myProfile?.gender === "అబ్బాయి";
  const displayJobs = isGroom ? BRIDE_PREFERRED_JOBS : GROOM_PREFERRED_JOBS;

  const toggleSubCaste = (s: string) => {
    setSubCastes((prev) =>
      prev.includes(s) ? prev.filter((item) => item !== s) : [...prev, s]
    );
  };

  const toggleEducation = (e: string) => {
    setEducations((prev) =>
      prev.includes(e) ? prev.filter((item) => item !== e) : [...prev, e]
    );
  };

  const toggleJob = (j: string) => {
    setJobs((prev) =>
      prev.includes(j) ? prev.filter((item) => item !== j) : [...prev, j]
    );
  };

  const toggleDistrict = (d: string) => {
    setDistricts((prev) =>
      prev.includes(d) ? prev.filter((item) => item !== d) : [...prev, d]
    );
  };

  // Picking a community is the member setting the criterion, so it always ends
  // the "any community" state. Previously the chip list was hidden whenever the
  // no-bar flag was on, which left "Any community" as the only control.
  const toggleCaste = (c: string) => {
    setCasteNoBar(false);
    setCastes((prev) =>
      prev.includes(c) ? prev.filter((item) => item !== c) : [...prev, c]
    );
  };

  const toggleMarital = (m: string) => {
    setMaritalStatuses((prev) =>
      prev.includes(m) ? prev.filter((item) => item !== m) : [...prev, m]
    );
  };

  // Dynamically aggregated subcastes based on selected castes
  const availableSubCastes = sortUniqueOptions(
    castes.flatMap((c) => CASTE_SUBCASTES[c] || [])
  );

  const filteredCastes = CASTES_DETAILED.filter((c) => {
    if (!casteSearch.trim()) return true;
    const q = casteSearch.toLowerCase();
    return c.en.toLowerCase().includes(q) || c.te.includes(q);
  });

  // Locations are grouped by what they actually are, so a district is never
  // listed next to a country. The old flat list also carried two USA entries
  // ("USA / NRI" and the country catalog's "USA / United States") and three
  // catch-alls ("Other", "Other Country", "Other Indian State").
  const locationGroups: { id: string; label: string; labelTe: string; items: string[] }[] = [
    { id: "ts", label: "Telangana districts", labelTe: "తెలంగాణ జిల్లాలు", items: TS_DISTRICTS },
    { id: "ap", label: "Andhra Pradesh districts", labelTe: "ఆంధ్రప్రదేశ్ జిల్లాలు", items: AP_DISTRICTS },
    { id: "states", label: "Other Indian states and cities", labelTe: "ఇతర భారత రాష్ట్రాలు, నగరాలు", items: OTHER_INDIAN_STATES.map((location) => location.en) },
    { id: "nri", label: "Other countries (NRI)", labelTe: "ఇతర దేశాలు (NRI)", items: NRI_COUNTRIES.map((country) => country.en) },
  ];
  // Values already saved on this account stay selectable even when they are a
  // retired label such as "USA / NRI", so an old preference never disappears.
  const legacyDistricts = districts.filter(
    (value) => !locationGroups.some((group) => group.items.includes(value)),
  );

  const matchesDistrictSearch = (value: string) => {
    if (!districtSearch.trim()) return true;
    const q = districtSearch.toLowerCase();
    const teName = DISTRICT_TELUGU[value] || "";
    return value.toLowerCase().includes(q) || teName.includes(q);
  };

  const visibleLocationGroups = locationGroups
    .map((group) => ({ ...group, items: sortUniqueOptions(group.items).filter(matchesDistrictSearch) }))
    .filter((group) => group.items.length > 0);
  const visibleLegacyDistricts = legacyDistricts.filter(matchesDistrictSearch);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (ageMin > ageMax) {
      setMsg({ ok: false, text: te ? "కనిష్ఠ వయస్సు గరిష్ఠ వయస్సు కంటే ఎక్కువ ఉండకూడదు." : "Minimum age must not exceed maximum age." });
      return;
    }
    const heightCentimeters = (height: string) => {
      const feet = height.match(/^(\d)[.']\s*(\d{1,2})/);
      if (feet) return Math.round((Number(feet[1]) * 12 + Number(feet[2])) * 2.54);
      const cm = height.match(/^(\d+)\s*cm$/i);
      return cm ? Number(cm[1]) : null;
    };
    const minHeight = heightCentimeters(heightMin), maxHeight = heightCentimeters(heightMax);
    if (minHeight !== null && maxHeight !== null && minHeight > maxHeight) {
      setMsg({ ok: false, text: te ? "కనిష్ఠ ఎత్తు గరిష్ఠ ఎత్తు కంటే ఎక్కువ ఉండకూడదు." : "Minimum height must not exceed maximum height." });
      return;
    }
    setSaving(true);
    setMsg(null);
    const payload = {
      tsap_id: myId,
      age_min: ageMin,
      age_max: ageMax,
      height_min: heightMin,
      height_max: heightMax,
      castes,
      sub_castes: subCastes,
      caste_no_bar: casteNoBar,
      educations,
      jobs,
      min_salary: minSalary,
      districts,
      marital_statuses: maritalStatuses,
      diet,
      notes,
    };

    try {
      const { ok, data, status } = await apiPost<Row>("/api/profile/preferences", payload);
      if (ok && data?.success) {
        setMsg({ ok: true, text: apiDisplayMessage(data, te, te ? "మీ ప్రాధాన్యతలు సేవ్ చేశాం." : "Your preferences have been saved.") });
        setMatchingCount(data.matching_count || 0);
        setPreviewMatches(data.preview_matches || []);
      } else if (status === 0) {
        setMsg({ ok: false, text: te ? "ప్రిఫరెన్సెస్ సేవ్ అయ్యాయో కన్ఫర్మ్ చేయలేకపోయాం. మళ్లీ ట్రై చేసే ముందు రీలోడ్ చేయండి." : "Could not confirm preferences were saved. Reload before retrying." });
      } else {
        setMsg({ ok: false, text: te ? "ప్రిఫరెన్సెస్ సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Preferences were not saved. Please retry." });
      }
    } catch {
      setMsg({ ok: false, text: te ? "ప్రిఫరెన్సెస్ సేవ్ అయ్యాయో కన్ఫర్మ్ చేయలేకపోయాం. మళ్లీ ట్రై చేసే ముందు రీలోడ్ చేయండి." : "Could not confirm preferences were saved. Reload before retrying." });
    } finally {
      setSaving(false);
    }
  };

  if (loadError && !loading) {
    return <div role="alert" className="mv-surface mv-surface__body border-rose-200 bg-rose-50 text-rose-900">
      <p>{te ? "మీ ప్రిఫరెన్సెస్ లోడ్ కాలేదు. సేవ్ చేయడానికి ముందు మళ్లీ ప్రయత్నించండి." : "Your preferences could not be loaded. Retry before making changes."}</p>
      <button type="button" className="mt-3 min-h-11 rounded-xl border px-4" onClick={() => { void loadPreferences(); }}>{te ? "మళ్లీ ప్రయత్నించండి" : "Retry loading preferences"}</button>
    </div>;
  }

  if (loading) {
    return (
      <div className="mv-surface mv-surface__body text-center text-sm font-bold text-slate-500">
        {te ? "మీ పార్ట్‌నర్ ప్రాధాన్యతలు లోడ్ అవుతున్నాయి…" : "Loading your partner preferences…"}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Banner with Match Count */}
      {/* Panel head: the same maroon surface head used by every member card,
          instead of a maroon→amber→rose gradient that fought the page. */}
      <div className="mv-surface mv-surface--head p-6 text-white">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="text-center sm:text-left">
            <span className="mb-2 inline-block rounded-full border border-white/25 bg-white/15 px-3 py-1 text-[10px] font-black uppercase tracking-wider">
              {te ? "స్మార్ట్ మ్యాచింగ్ ఫిల్టర్లు" : "Smart matching filters"}
            </span>
            <h2 className="text-xl font-black sm:text-2xl">
              {te ? "మీకు ఎలాంటి సంబంధం కావాలి?" : "What are you looking for in a match?"}
            </h2>
            <p className="mt-1 max-w-xl text-xs text-white/85 sm:text-sm">
              {te ? "మీ వయస్సు, సమాజం, విద్య, ఉద్యోగం మరియు ప్రాంత ప్రాధాన్యతలను సేవ్ చేసుకోండి. సరిపోలే ప్రొఫైల్‌లను వెతుకుడులో చూడండి." : "Save your preferred age, community, education, occupation, and locations. Use them to filter member-submitted profiles."}
            </p>
          </div>

          <div className="min-w-[160px] shrink-0 rounded-2xl border border-white/20 bg-white/10 p-4 text-center">
            <span className="block text-xs font-bold text-white/80">{te ? "సరిపోలిన ప్రొఫైల్‌లు" : "Matching profiles"}</span>
            <span className="block text-3xl font-black text-[#f0d580]">{matchingCount}</span>
            <span className="text-[11px] text-white/80">{te ? "మీ ప్రాధాన్యతలకు సరిపోయేవి" : "Based on your preferences"}</span>
          </div>
        </div>

        {/* Quick View Matches Button */}
        {matchingCount > 0 && (
          <div className="mt-4 pt-4 border-t border-white/20 flex flex-wrap items-center justify-between gap-3">
            <div className="flex -space-x-2 overflow-hidden">
              {previewMatches.slice(0, 4).map((pm, idx) => (
                <div key={idx} className="w-8 h-8 rounded-full border-2 border-white bg-amber-100 flex items-center justify-center text-xs font-bold text-maroon overflow-hidden">
                  {pm.photo_url ? (
                    <Image src={pm.photo_url} alt="" width={32} height={32} unoptimized className="w-full h-full object-cover" />
                  ) : (
                    <span>{pm.gender === "Bride" ? (te ? "వధువు" : "Bride") : (te ? "వరుడు" : "Groom")}</span>
                  )}
                </div>
              ))}
            </div>
            <Link
              href="/matches"
              className="mv-btn min-h-11 bg-white px-4 text-xs font-black text-[#7A0C2E] hover:bg-[#fff1ee]"
            >
              {te ? ` ${matchingCount} సరిపోలిన ప్రొఫైల్‌లను చూడండి` : ` View ${matchingCount} matching profiles`}
            </Link>
          </div>
        )}
      </div>

      <form onSubmit={handleSave} className="mv-surface mv-surface__body space-y-6">
        {msg && <p ref={feedbackRef} role={msg.ok ? "status" : "alert"} className={`rounded-xl border p-3 text-sm ${msg.ok ? "border-emerald-300 bg-emerald-50 text-emerald-900" : "border-rose-200 bg-rose-50 text-rose-900"}`}>{msg.text}</p>}

        {/*  SMART 1-CLICK MATCH PRESETS (త్వరిత ఎంపికలు) */}
        <div className="mv-note space-y-2 !p-4">
          <div className="flex items-center justify-between">
            <span className="text-xs font-black text-maroon flex items-center gap-1.5 uppercase tracking-wide">
              <span><Zap aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{te ? "స్మార్ట్ 1-క్లిక్ ఎంపికలు" : "Quick preference presets"}</span>
            </span>
            <span className="text-[10px] text-slate-500 font-bold">{te ? "ఒక్క క్లిక్‌తో ప్రాధాన్యతలు సెట్ చేయండి" : "Set preferences in one click"}</span>
          </div>

          <div className="flex flex-wrap gap-2 pt-1">
            {myProfile?.caste && (
              <button
                type="button"
                onClick={() => {
                  setCasteNoBar(false);
                  setCastes([myProfile.caste]);
                  setDistricts(["Hyderabad", "Ranga Reddy", "Medchal-Malkajgiri"]);
                }}
                className="px-3 py-1.5 rounded-xl text-xs font-black bg-white border border-amber-300 text-maroon shadow-xs hover:bg-amber-100 transition flex items-center gap-1 min-h-11"
              >
                <span><Heart aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span>
                <span>{te ? `నా సమాజం (${myProfile.caste}) + హైదరాబాద్` : `My community (${myProfile.caste}) + Hyderabad`}</span>
              </button>
            )}

            {/* Housewife / Homemaker Preset for Grooms */}
            {isGroom && (
              <button
                type="button"
                onClick={() => {
                  setJobs(["Housewife / Homemaker (గృహిణి)", "Not Working / Looking for Job"]);
                }}
                className="px-3 py-1.5 rounded-xl text-xs font-black bg-white border border-rose-300 text-rose-800 shadow-xs hover:bg-rose-50 transition flex items-center gap-1 min-h-11"
              >
                <span><House aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span>
                <span>{te ? "గృహిణి ప్రొఫైల్‌లు మాత్రమే" : "Housewife / homemaker profiles"}</span>
              </button>
            )}

            <button
              type="button"
              onClick={() => {
                setEducations(["B.Tech / B.E.", "M.Tech / M.E.", "MS (USA / Abroad)", "MBA / PGDM"]);
                setJobs(["Software / IT Professional"]);
                setDistricts(["Hyderabad", "Ranga Reddy", "Medchal-Malkajgiri"]);
              }}
              className="px-3 py-1.5 rounded-xl text-xs font-black bg-white border border-blue-300 text-blue-800 shadow-xs hover:bg-blue-50 transition flex items-center gap-1 min-h-11"
            >
              <span><Laptop aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span>
              <span>{te ? "సాఫ్ట్‌వేర్ / IT నిపుణులు" : "Software / IT professionals"}</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setJobs(["Govt Employee / PSU", "Govt Employee (Central / State)", "Bank Officer / PO / Manager", "IAS / IPS / Civil Services / Group 1"]);
              }}
              className="px-3 py-1.5 rounded-xl text-xs font-black bg-white border border-emerald-300 text-emerald-800 shadow-xs hover:bg-emerald-50 transition flex items-center gap-1 min-h-11"
            >
              <span><Landmark aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span>
              <span>{te ? "గవర్నమెంట్ ఉద్యోగులు" : "Government employees"}</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setDistricts(["USA / NRI", "Other"]);
                setEducations(["MS (USA / Abroad)", "B.Tech / B.E.", "M.Tech / M.E."]);
                setJobs(["NRI / Working Abroad", "Software / IT Professional"]);
              }}
              className="px-3 py-1.5 rounded-xl text-xs font-black bg-white border border-indigo-300 text-indigo-800 shadow-xs hover:bg-indigo-50 transition flex items-center gap-1 min-h-11"
            >
              <span><Globe aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span>
              <span>{te ? "NRI సంబంధాలు (USA / విదేశాలు)" : "NRI matches (USA / abroad)"}</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setCasteNoBar(true);
                setCastes([]);
              }}
              className="px-3 py-1.5 rounded-xl text-xs font-black bg-white border border-purple-300 text-purple-800 shadow-xs hover:bg-purple-50 transition flex items-center gap-1 min-h-11"
            >
              <span><Heart aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span>
              <span>{te ? "కుల లిమిట్ లేదు" : "Any community"}</span>
            </button>

          </div>
        </div>

        {/* 1. Age & Height Compatibility */}
        <div className="space-y-3">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <h3 className="text-sm font-black text-maroon uppercase tracking-wider flex items-center gap-2">
              <span><Cake aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{te ? "వయస్సు & ఎత్తు పరిధి" : "Age and height range"}</span>
            </h3>
            <span className="text-xs font-bold text-[#7A0C2E] bg-amber-50 px-3 py-1 rounded-full border border-amber-200">
              {te ? `${ageMin} నుండి ${ageMax} సం. • ${heightMin} నుండి ${heightMax}` : `${ageMin}–${ageMax} years • ${heightMin}–${heightMax}`}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <div>
              <label className="font-bold text-slate-800 block mb-1">{te ? "కనిష్ఠ వయస్సు" : "Minimum age"}:</label>
              <select aria-label={te ? "కనిష్ఠ వయస్సు" : "Minimum age"}
                value={ageMin}
                onChange={(e) => setAgeMin(Number(e.target.value))}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white font-bold text-slate-800 focus:outline-none focus:border-maroon"
              >
                {[...new Set([...Array.from({ length: 53 }, (_, i) => i + 18), ageMin])].sort((a, b) => a - b).map((a) => (
                  <option key={a} value={a}>
                    {te ? `${a} సంవత్సరాలు` : `${a} years`}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="font-bold text-slate-800 block mb-1">{te ? "గరిష్ఠ వయస్సు" : "Maximum age"}:</label>
              <select aria-label={te ? "గరిష్ఠ వయస్సు" : "Maximum age"}
                value={ageMax}
                onChange={(e) => setAgeMax(Number(e.target.value))}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white font-bold text-slate-800 focus:outline-none focus:border-maroon"
              >
                {[...new Set([...Array.from({ length: 53 }, (_, i) => i + 18), ageMax])].sort((a, b) => a - b).map((a) => (
                  <option key={a} value={a}>
                    {te ? `${a} సంవత్సరాలు` : `${a} years`}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="font-bold text-slate-800 block mb-1">{te ? "కనిష్ఠ ఎత్తు" : "Minimum height"}:</label>
              <select aria-label={te ? "కనిష్ఠ ఎత్తు" : "Minimum height"}
                value={heightMin}
                onChange={(e) => setHeightMin(e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white font-bold text-slate-800 focus:outline-none focus:border-maroon"
              >
                <option value="">{te ? "ఏదైనా" : "Any"}</option>
                {[...new Set([...HEIGHTS, heightMin, heightMax])].filter(Boolean).map((h) => (
                  <option key={h} value={h}>
                    {h}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="font-bold text-slate-800 block mb-1">{te ? "గరిష్ఠ ఎత్తు" : "Maximum height"}:</label>
              <select aria-label={te ? "గరిష్ఠ ఎత్తు" : "Maximum height"}
                value={heightMax}
                onChange={(e) => setHeightMax(e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white font-bold text-slate-800 focus:outline-none focus:border-maroon"
              >
                <option value="">{te ? "ఏదైనా" : "Any"}</option>
                {[...new Set([...HEIGHTS, heightMin, heightMax])].filter(Boolean).map((h) => (
                  <option key={h} value={h}>
                    {h}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {/* 2. Castes Multi-Select */}
        <div className="space-y-3 border-t border-slate-100 pt-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-2">
            <h3 className="text-sm font-black text-maroon uppercase tracking-wider flex items-center gap-2">
              <span><Landmark aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{te ? "కోరుకునే సమాజాలు (అనేకం ఎంచుకోవచ్చు)" : "Preferred communities (select any)"}</span>
            </h3>
            <div className="flex items-center gap-2">
              <label className="flex items-center gap-1.5 text-xs font-bold text-slate-700 bg-amber-50 px-3 py-1 rounded-full border border-amber-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={casteNoBar}
                  onChange={(e) => {
                    setCasteNoBar(e.target.checked);
                    if (e.target.checked) setCastes([]);
                  }}
                  className="rounded accent-maroon"
                />
                <span>{te ? "అన్ని సమాజాలు పర్వాలేదు" : "Any community"}</span>
              </label>

              {myProfile?.caste && (
                <button
                  type="button"
                  onClick={() => {
                    setCasteNoBar(false);
                    setCastes([myProfile.caste]);
                  }}
                  className="text-[11px] font-bold text-maroon underline hover:text-amber-800"
                >
                  {te ? `నా సమాజం (${myProfile.caste}) మాత్రమే` : `My community only (${myProfile.caste})`}
                </button>
              )}
            </div>
          </div>

          {/* The chip list stays available even while "Any community" is on:
              a member whose profile has no caste used to see only that checkbox,
              so no community criterion could be set at all. Picking a chip turns
              the no-bar state off (see toggleCaste). */}
          {(
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <input aria-label={te ? "సమాజం లేదా ఉపసమాజం పేరుతో వెతకండి" : "Search communities or sub-communities"}
                  type="text"
                  value={casteSearch}
                  onChange={(e) => setCasteSearch(e.target.value)}
                  placeholder={te ? "సమాజం లేదా ఉపసమాజం పేరుతో వెతకండి" : "Search communities or sub-communities"}
                  className="w-full p-2.5 border border-slate-200 rounded-xl text-xs focus:outline-none focus:border-maroon"
                />
                {castes.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setCastes([])}
                    className="shrink-0 px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-bold rounded-xl"
                  >
                    {te ? `క్లియర్ (${castes.length})` : `Clear (${castes.length})`}
                  </button>
                )}
              </div>

              {/* Caste Chips */}
              <div className="flex flex-wrap gap-1.5 max-h-48 overflow-y-auto p-2 border border-slate-100 rounded-2xl bg-slate-50/50">
                {filteredCastes.map((c) => {
                  const isSel = castes.includes(c.en);
                  return (
                    <button
                      type="button"
                      key={c.en}
                      onClick={() => toggleCaste(c.en)}
                      className={`mv-btn min-h-11 px-3 py-1.5 text-xs font-bold ${
                        isSel
                          ? "bg-[#7A0C2E] text-white shadow-xs"
                          : "bg-white border border-slate-200 text-slate-700 hover:border-gold hover:bg-amber-50"
                      }`}
                    >
                      <span>{isSel ? "✓" : "+"}</span>
                      <span>{te ? c.display : c.en}</span>
                    </button>
                  );
                })}
              </div>

              {/* Selected Sub-castes if available */}
              {availableSubCastes.length > 0 && (
                <div className="pt-2 space-y-1.5">
                  <span className="text-xs font-bold text-slate-700 block">
                    {te ? "ఉపకులాలు (ఐచ్ఛికం):" : "Sub-communities (optional):"}
                  </span>
                  <div className="flex flex-wrap gap-1.5 max-h-28 overflow-y-auto p-2 border border-slate-100 rounded-2xl bg-amber-50/40">
                    {availableSubCastes.map((sub) => {
                      const isSubSel = subCastes.includes(sub);
                      return (
                        <button
                          type="button"
                          key={sub}
                          onClick={() => toggleSubCaste(sub)}
                          className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition flex items-center gap-1 ${
                            isSubSel
                              ? "bg-amber-600 text-white shadow-xs"
                              : "bg-white border border-amber-200 text-slate-700 hover:bg-amber-100"
                          }`}
                        >
                          <span>{isSubSel ? "✓" : "+"}</span>
                          <span>{sub}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* 3. Education Multi-Select */}
        <div className="space-y-3 border-t border-slate-100 pt-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-2">
            <h3 className="text-sm font-black text-maroon uppercase tracking-wider flex items-center gap-2">
              <span><GraduationCap aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{te ? "కోరుకునే ఎడ్యుకేషన్‌లు" : "Preferred education"}</span>
            </h3>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() =>
                  setEducations([
                    "B.Tech / B.E.",
                    "M.Tech / M.E.",
                    "MS (USA / Abroad)",
                    "MBBS / MD / MS",
                    "MBA / PGDM",
                    "MCA",
                  ])
                }
                className="text-[11px] font-bold text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200 hover:bg-emerald-100 min-h-11"
              >
                {te ? "+ ప్రొఫెషనల్ / IT డిగ్రీలు" : "+ Professional and IT degrees"}
              </button>
              {educations.length > 0 && (
                <button
                  type="button"
                  onClick={() => setEducations([])}
                  className="text-[11px] font-bold text-slate-500 hover:text-slate-800"
                >
                  {te ? `క్లియర్ (${educations.length})` : `Clear (${educations.length})`}
                </button>
              )}
            </div>

          </div>

          <div className="flex flex-wrap gap-1.5 p-2 border border-slate-100 rounded-2xl bg-slate-50/50">
            {[
              "B.Tech / B.E.",
              "M.Tech / M.E.",
              "MS (USA / Abroad)",
              "MBBS / MD / MS",
              "B.Pharm / M.Pharm",
              "MBA / PGDM",
              "MCA",
              "CA / CS / ICWA",
              "Degree (B.Sc / B.Com / B.A)",
              "Post Graduate (M.Sc / M.Com / M.A)",
              "Ph.D / Doctorate",
              "Polytechnic / Diploma",
              "Inter / 12th",
            ].map((e) => {
              const isSel = educations.includes(e);
              return (
                <button
                  type="button"
                  key={e}
                  onClick={() => toggleEducation(e)}
                  className={`mv-btn min-h-11 px-3 py-1.5 text-xs font-bold ${
                    isSel
                      ? "bg-[#7A0C2E] text-white shadow-xs"
                      : "bg-white border border-slate-200 text-slate-700 hover:border-gold hover:bg-amber-50"
                  }`}
                >
                  <span>{isSel ? "✓" : "+"}</span>
                  <span>{e}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* 4. Profession / Jobs Multi-Select */}
        <div className="space-y-3 border-t border-slate-100 pt-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-2">
            <h3 className="text-sm font-black text-maroon uppercase tracking-wider flex items-center gap-2">
              <span><BriefcaseBusiness aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{te ? "కోరుకునే ఉద్యోగాలు / వృత్తులు" : "Preferred jobs and occupations"}</span>
            </h3>
            <div className="flex items-center gap-2 flex-wrap">
              {isGroom ? (
                <>
                  <button
                    type="button"
                    onClick={() => setJobs(["Housewife / Homemaker (గృహిణి)", "Not Working / Looking for Job"])}
                    className="text-[11px] font-black text-rose-800 bg-rose-50 px-2.5 py-1 rounded-full border border-rose-200 hover:bg-rose-100 min-h-11"
                  >
                    {te ? "గృహిణి మాత్రమే" : "Housewife / homemaker only"}
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setJobs([
                        "Software / IT Professional",
                        "Govt Employee / PSU / Bank",
                        "Doctor / Medical / Healthcare",
                        "Teacher / Lecturer / Professor",
                      ])
                    }
                    className="text-[11px] font-black text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200 hover:bg-emerald-100 min-h-11"
                  >
                    {te ? "ఉద్యోగం చేసే వధువులు" : "Working brides"}
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() =>
                    setJobs([
                      "Software / IT Professional",
                      "Govt Employee / PSU (Central / State)",
                      "Doctor / Surgeon / Medical Specialist",
                      "Bank Officer / PO / Manager",
                      "Business Owner / Industrialist / Builder",
                    ])
                  }
                  className="text-[11px] font-bold text-amber-800 bg-amber-50 px-2.5 py-1 rounded-full border border-amber-200 hover:bg-amber-100 min-h-11"
                >
                  {te ? "+ ప్రముఖ వృత్తులు" : "+ Popular occupations"}
                </button>
              )}
              {jobs.length > 0 && (
                <button
                  type="button"
                  onClick={() => setJobs([])}
                  className="text-[11px] font-bold text-slate-500 hover:text-slate-800"
                >
                  {te ? `క్లియర్ (${jobs.length})` : `Clear (${jobs.length})`}
                </button>
              )}
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5 p-2 border border-slate-100 rounded-2xl bg-slate-50/50">
            {displayJobs.map((j) => {
              const isSel = jobs.includes(j);
              const isHousewife = j.includes("Housewife") || j.includes("Homemaker") || j.includes("గృహిణి");
              return (
                <button
                  type="button"
                  key={j}
                  onClick={() => toggleJob(j)}
                  className={`mv-btn min-h-11 px-3 py-1.5 text-xs font-bold ${
                    isSel
                      ? isHousewife
                        ? "bg-rose-700 text-white shadow-xs"
                        : "bg-[#7A0C2E] text-white shadow-xs"
                      : isHousewife
                      ? "bg-rose-50 border border-rose-300 text-rose-900 hover:bg-rose-100"
                      : "bg-white border border-slate-200 text-slate-700 hover:border-gold hover:bg-amber-50"
                  }`}
                >
                  <span>{isSel ? "✓" : "+"}</span>
                  <span>{!te && j === "Housewife / Homemaker (గృహిణి)" ? "Housewife / homemaker" : j}</span>
                </button>
              );
            })}
          </div>

          {/* Minimum Income Bracket */}
          <div className="pt-2">
            <label className="font-bold text-slate-800 block text-xs mb-1">
              {te ? "మినిమమ్ వార్షిక ఆదాయం" : "Minimum annual income"}:
            </label>
            <select aria-label={te ? "కనిష్ఠ ఆదాయం" : "Minimum income"}
              value={minSalary}
              onChange={(e) => setMinSalary(e.target.value)}
              className="w-full sm:w-72 p-2.5 border border-slate-200 rounded-xl bg-white text-xs font-bold text-slate-800 focus:outline-none focus:border-maroon"
            >
              <option value="Any">{te ? "ఏదైనా ఆదాయం" : "Any salary"}</option>
              <option value="₹3 - 5 Lakhs / year">{te ? "₹3–5 లక్షలు / సంవత్సరం" : "₹3–5 lakh / year"}</option>
              <option value="₹5 - 7 Lakhs / year">{te ? "₹5–7 లక్షలు / సంవత్సరం" : "₹5–7 lakh / year"}</option>
              <option value="₹7 - 10 Lakhs / year">{te ? "₹7–10 లక్షలు / సంవత్సరం" : "₹7–10 lakh / year"}</option>
              <option value="₹10 - 15 Lakhs / year">{te ? "₹10–15 లక్షలు / సంవత్సరం" : "₹10–15 lakh / year"}</option>
              <option value="₹15 - 25 Lakhs / year">{te ? "₹15–25 లక్షలు / సంవత్సరం" : "₹15–25 lakh / year"}</option>
              <option value="₹25 - 50 Lakhs / year">{te ? "₹25–50 లక్షలు / సంవత్సరం" : "₹25–50 lakh / year"}</option>
              <option value="₹50+ Lakhs (NRI / High Networth)">{te ? "₹50+ లక్షలు (NRI / ఎక్కువ ఆదాయం)" : "₹50+ lakh (NRI / high income)"}</option>
            </select>
          </div>
        </div>

        {/* 5. Districts Multi-Select */}
        <div className="space-y-3 border-t border-slate-100 pt-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-2">
            <h3 className="text-sm font-black text-maroon uppercase tracking-wider flex items-center gap-2">
              <span><MapPin aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{te ? "కోరుకునే జిల్లాలు & ప్రాంతాలు" : "Preferred districts and locations"}</span>
            </h3>
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() =>
                  setDistricts(["Hyderabad", "Ranga Reddy", "Medchal-Malkajgiri", "Sangareddy"])
                }
                className="text-[11px] font-bold text-slate-800 bg-amber-50 px-2.5 py-1 rounded-full border border-amber-200 hover:bg-amber-100 min-h-11"
              >
                {te ? "హైదరాబాద్ మెట్రో" : "Hyderabad metro"}
              </button>
              <button
                type="button"
                onClick={() => setDistricts([...TS_DISTRICTS])}
                className="text-[11px] font-bold text-indigo-800 bg-indigo-50 px-2.5 py-1 rounded-full border border-indigo-200 hover:bg-indigo-100 min-h-11"
              >
                {te ? "తెలంగాణ అన్నీ" : "All Telangana"}
              </button>
              <button
                type="button"
                onClick={() => setDistricts([...AP_DISTRICTS])}
                className="text-[11px] font-bold text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-full border border-emerald-200 hover:bg-emerald-100 min-h-11"
              >
                {te ? "ఆంధ్రప్రదేశ్ అన్నీ" : "All Andhra Pradesh"}
              </button>
              {districts.length > 0 && (
                <button
                  type="button"
                  onClick={() => setDistricts([])}
                  className="text-[11px] font-bold text-slate-500 hover:text-slate-800"
                >
                  {te ? `క్లియర్ (${districts.length})` : `Clear (${districts.length})`}
                </button>
              )}
            </div>
          </div>

          <div className="space-y-2">
            <input aria-label={te ? "జిల్లాను వెతకండి (ఉదా: Hyderabad, Warangal, Guntur)…" : "Search districts (e.g. Hyderabad, Warangal, Guntur)…"}
              type="text"
              value={districtSearch}
              onChange={(e) => setDistrictSearch(e.target.value)}
              placeholder={te ? "జిల్లాను వెతకండి (ఉదా: Hyderabad, Warangal, Guntur)…" : "Search districts (e.g. Hyderabad, Warangal, Guntur)…"}
              className="w-full p-2.5 border border-slate-200 rounded-xl text-xs focus:outline-none focus:border-maroon"
            />

            <div className="max-h-56 overflow-y-auto space-y-2 p-2 border border-slate-100 rounded-2xl bg-slate-50/50">
              {visibleLocationGroups.length === 0 && visibleLegacyDistricts.length === 0 && (
                <p className="px-1 py-2 text-xs font-semibold text-slate-500">
                  {te ? "ఈ పేరుతో ప్రాంతం లేదు. వేరే పేరుతో వెతకండి." : "No location matches that search. Try another name."}
                </p>
              )}
              {visibleLocationGroups.map((group) => (
                <div key={group.id} className="space-y-1">
                  <p className="px-1 text-[10px] font-black uppercase tracking-wide text-slate-500">
                    {te ? group.labelTe : group.label}
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {group.items.map((d) => {
                      const isSel = districts.includes(d);
                      const teName = DISTRICT_TELUGU[d] || "";
                      return (
                        <button
                          type="button"
                          key={`${group.id}:${d}`}
                          onClick={() => toggleDistrict(d)}
                          className={`mv-btn min-h-11 px-3 py-1.5 text-xs font-bold ${
                            isSel
                              ? "bg-[#7A0C2E] text-white shadow-xs"
                              : "bg-white border border-slate-200 text-slate-700 hover:border-gold hover:bg-amber-50"
                          }`}
                        >
                          <span>{isSel ? "✓" : "+"}</span>
                          <span>{te ? `${d} ${teName ? `(${teName})` : ""}` : d}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
              {visibleLegacyDistricts.length > 0 && (
                <div className="space-y-1">
                  <p className="px-1 text-[10px] font-black uppercase tracking-wide text-slate-500">
                    {te ? "మీరు ఇంతకు ముందు ఎంచుకున్నవి" : "Saved on your account"}
                  </p>
                  <div className="flex flex-wrap gap-1.5">
                    {visibleLegacyDistricts.map((d) => (
                      <button
                        type="button"
                        key={`legacy:${d}`}
                        onClick={() => toggleDistrict(d)}
                        className={`mv-btn min-h-11 px-3 py-1.5 text-xs font-bold ${
                          districts.includes(d)
                            ? "bg-[#7A0C2E] text-white shadow-xs"
                            : "bg-white border border-slate-200 text-slate-700 hover:border-gold hover:bg-amber-50"
                        }`}
                      >
                        <span>{districts.includes(d) ? "✓" : "+"}</span>
                        <span>{d}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* 6. Marital Status & Diet */}
        <div className="space-y-3 border-t border-slate-100 pt-4">
          <h3 className="text-sm font-black text-maroon uppercase tracking-wider flex items-center gap-2 border-b border-slate-100 pb-2">
            <span><Heart aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{te ? "వైవాహిక స్టేటస్ & ఇతర అలవాట్లు" : "Marital status and lifestyle"}</span>
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
            <div>
              <label className="font-bold text-slate-800 block mb-1.5">{te ? "వైవాహిక స్టేటస్" : "Marital status"}:</label>
              <div className="flex flex-wrap gap-1.5">
                {[
                  { v: "Never Married", l: te ? "మొదటి వివాహం" : "Never married" },
                  { v: "Divorced", l: te ? "విడాకులు" : "Divorced" },
                  { v: "Widowed", l: te ? "వితంతువు / విధురుడు" : "Widowed" },
                ].map((m) => {
                  const isSel = maritalStatuses.includes(m.v);
                  return (
                    <button
                      type="button"
                      key={m.v}
                      onClick={() => toggleMarital(m.v)}
                      className={`mv-btn min-h-11 px-3 py-1.5 text-xs font-bold ${
                        isSel
                          ? "bg-[#7A0C2E] text-white shadow-xs"
                          : "bg-white border border-slate-200 text-slate-700 hover:border-gold hover:bg-amber-50"
                      }`}
                    >
                      <span>{isSel ? "✓" : "+"}</span>
                      <span>{m.l}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="font-bold text-slate-800 block mb-1.5">{te ? "ఆహారపు అలవాటు" : "Diet"}:</label>
              <select aria-label={te ? "ఆహార అలవాటు" : "Diet preference"}
                value={diet}
                onChange={(e) => setDiet(e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white font-bold text-slate-800 focus:outline-none focus:border-maroon"
              >
                <option value="Any">{te ? "ఏదైనా" : "Any diet"}</option>
                <option value="Vegetarian">{te ? "శాఖాహారం మాత్రమే" : "Vegetarian"}</option>
                <option value="Non-Vegetarian">{te ? "మాంసాహారం" : "Non-vegetarian"}</option>
              </select>
            </div>
          </div>
        </div>

        {/* 7. Save Action Bar */}
        <div className="pt-4 border-t border-slate-200 flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="text-xs text-slate-600 font-medium text-center sm:text-left">
            {te ? "సేవ్ చేసిన తర్వాత మీ ప్రాధాన్యతలకు సరిపోయే ప్రొఫైల్‌ల సంఖ్య అప్‌డేట్ అవుతుంది." : "Saving updates the count of profiles matching your preferences."}
          </div>

          <button
            type="submit"
            disabled={saving}
            className="w-full sm:w-auto px-8 py-3.5 rounded-2xl gold-gradient text-maroon text-sm font-black shadow-md hover:brightness-105 transition flex items-center justify-center gap-2 disabled:opacity-50"
          >
            {saving ? (te ? "సేవ్ అవుతోంది…" : "Saving…") : te ? "నా ప్రాధాన్యతలను సేవ్ చేయండి" : "Save preferences"}
          </button>
        </div>
      </form>
    </div>
  );
}

/* =================  PROFILE COMPLETION & EDIT PANEL ================= */
function EditProfilePanel({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const T = (telugu: string, english: string) => (te ? telugu : english);
  const [profile, setProfile] = useState<Row>({});
  const [score, setScore] = useState<number>(0);
  const [missing, setMissing] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [readError, setReadError] = useState(false);
  const readEpoch = useRef(0);
  const completionEpoch = useRef(0);
  const [completionUnavailable, setCompletionUnavailable] = useState(false);
  const [refreshingCompletion, setRefreshingCompletion] = useState(false);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [msg, setMsgState] = useState<{ ok: boolean; text: string } | null>(null);
  // A save that finishes after a language toggle still holds the old render's closure and
  // would compose its note in the old language. Each render's setMsg drops a non-empty
  // note when the live language has moved on.
  const liveLang = useRef(lang);
  useEffect(() => { liveLang.current = lang; }, [lang]);
  const setMsg = useCallback((m: { ok: boolean; text: string } | null) => { if (m && lang !== liveLang.current) return; setMsgState(m); }, [lang]);
  // See the note in PartnerPreferencesPanel: an in-place language toggle cannot restyle a
  // sentence composed before it, so this save confirmation or failure is dropped.
  useEffect(() => { setMsg(null); }, [lang, setMsg]);
  const feedbackRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const feedback = feedbackRef.current;
    if (!msg || msg.ok || !feedback) return;
    let frame = 0, active = true;
    const keepVisible = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        if (!active || document.activeElement !== feedback) return;
        const bounds = feedback.getBoundingClientRect();
        if (bounds.top < 72 || bounds.bottom > window.innerHeight - 72) {
          feedback.scrollIntoView({ block: "center", behavior: "instant" });
        }
      });
    };
    feedback.scrollIntoView({ block: "center", behavior: "instant" });
    feedback.focus({ preventScroll: true });
    // Fonts/summary content can finish laying out after the failed save.
    // Correct that shift only while this alert still owns keyboard focus.
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(keepVisible) : null;
    if (feedback.previousElementSibling) observer?.observe(feedback.previousElementSibling, { box: "border-box" });
    observer?.observe(feedback, { box: "border-box" });
    void document.fonts.ready.then(() => { if (active) keepVisible(); });
    keepVisible();
    return () => { active = false; cancelAnimationFrame(frame); observer?.disconnect(); };
  }, [msg]);
  const selectedCaste = String(profile.caste || "");
  const isListedCaste = CASTES.some((caste) =>
    caste !== OTHER_COMMUNITY_OPTION && caste.toLocaleLowerCase("en") === selectedCaste.toLocaleLowerCase("en")
  );
  const casteSelectValue = isListedCaste ? selectedCaste : OTHER_COMMUNITY_OPTION;
  const customCasteValue = casteSelectValue === OTHER_COMMUNITY_OPTION
    ? String(profile.caste_custom || (selectedCaste !== OTHER_COMMUNITY_OPTION ? selectedCaste : ""))
    : "";
  const fieldLabels: Record<string, string> = {
    full_name: T("పూర్తి పేరు", "Full name"), gender: T("లింగం", "Gender"), dob: T("పుట్టిన తేదీ", "Date of birth"),
    height: T("ఎత్తు", "Height"), marital_status: T("వైవాహిక స్టేటస్", "Marital status"), caste: T("సమాజం", "Community"),
    sub_caste: T("ఉప-సమాజం", "Sub-community"), gothram: T("గోత్రం", "Gothram"), star: T("నక్షత్రం", "Nakshatram"),
    rasi: T("రాశి", "Rasi"), education: T("విద్య", "Education"), education_detail: T("విద్య వివరాలు", "Education details"),
    job: T("వృత్తి", "Occupation"), company: T("కంపెనీ", "Company"), salary: T("వార్షిక ఆదాయం", "Annual income"),
    work_type: T("పని రకం", "Work type"), work_location: T("పని ప్రదేశం", "Work location"), father_name: T("తండ్రి పేరు", "Father’s name"),
    father_occupation: T("తండ్రి వృత్తి", "Father’s occupation"), mother_name: T("తల్లి పేరు", "Mother’s name"),
    native_place: T("సొంత ఊరు", "Native place"), state: T("రాష్ట్రం", "State"), district: T("జిల్లా", "District"),
    phone: T("ఫోన్ నంబర్", "Phone number"), about_myself: T("నా గురించి", "About me"), photo_url: T("ఫోటో", "Photo"),
  };

  /** Missing fields that have a control on this page can be focused directly. */
  const FOCUSABLE_FIELDS = new Set([
    "full_name", "dob", "height", "marital_status", "sub_caste", "gothram", "star", "rasi",
    "education", "education_detail", "job", "company", "salary", "work_type", "work_location", "district", "father_name", "father_occupation",
    "mother_name", "native_place", "expectations", "about_myself", "photo_url",
  ]);

  const nextSteps = missing
    .filter((field) => fieldLabels[field] || field)
    .slice(0, 6)
    .map((field) => ({
      field,
      label: fieldLabels[field] || String(field).replaceAll("_", ""),
      focusable: FOCUSABLE_FIELDS.has(field),
    }));

  const focusField = (field: string) => {
    const control = document.getElementById(`me-${field}`);
    if (!control) return;
    control.scrollIntoView({ behavior: "smooth", block: "center" });
    // preventScroll avoids fighting the smooth scroll we just started.
    (control as HTMLElement).focus({ preventScroll: true });
  };

  const validProfileRead = useCallback((data: Row) => (
    data?.success === true && data.profile && typeof data.profile === "object" && !Array.isArray(data.profile) &&
    String(data.profile.tsap_id || "").toUpperCase() === myId.toUpperCase() &&
    typeof data.completeness_score === "number" && Number.isFinite(data.completeness_score) &&
    data.completeness_score >= 0 && data.completeness_score <= 100 &&
    Array.isArray(data.missing_fields) && data.missing_fields.every((field: unknown) => typeof field === "string")
  ), [myId]);

  const refreshCompletion = useCallback(async () => {
    const epoch = ++completionEpoch.current;
    setRefreshingCompletion(true);
    try {
      const res = await fetch(`/api/profile/${encodeURIComponent(myId)}`, { headers: authHeaders() });
      const data = await readApiJson(res);
      if (epoch !== completionEpoch.current) return;
      if (!res.ok || !validProfileRead(data)) throw new Error("Completion read unavailable");
      // Only update saved completion facts. Never overwrite unsaved profile fields.
      setScore(data.completeness_score); setMissing(data.missing_fields);
      setCompletionUnavailable(false);
    } catch {
      if (epoch === completionEpoch.current) setCompletionUnavailable(true);
    } finally {
      if (epoch === completionEpoch.current) setRefreshingCompletion(false);
    }
  }, [myId, validProfileRead]);

  const loadProfile = useCallback(async () => {
    const epoch = ++readEpoch.current;
    setLoading(true); setReadError(false);
    try {
      const res = await fetch(`/api/profile/${encodeURIComponent(myId)}`, { headers: authHeaders() });
      const d = await readApiJson(res);
      if (epoch !== readEpoch.current) return;
      if (!res.ok || !validProfileRead(d)) {
        throw new Error("Profile read unavailable");
      }
      setProfile(d.profile); setScore(d.completeness_score); setMissing(d.missing_fields);
    } catch {
      if (epoch === readEpoch.current) setReadError(true);
    } finally {
      if (epoch === readEpoch.current) setLoading(false);
    }
  }, [myId, validProfileRead]);

  useEffect(() => {
    void loadProfile();
    return () => { readEpoch.current++; completionEpoch.current++; };
  }, [loadProfile]);

  const setField = (k: string, v: any) => {
    setDirty(true);
    setProfile((prev) => ({ ...prev, [k]: v }));
  };

  /**
   * The single write path for this page. Split out of the form handler so the
   * review panel can await a real save before it tells the member anything is
   * stored: the promise "nothing you typed is lost" is only true once this
   * returns true.
   */
  useEffect(() => {
    // A member who types and then reloads loses the keystroke: the form writes to
    // state and only the save posts it. Warn while there is unsaved work.
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  // Ask the server what it now holds, and compare it with what the member typed.
  // Used only when a save neither answered nor failed: the answer decides what
  // the member is told, so it is checked rather than assumed.
  const verifySaved = async (): Promise<boolean> => {
    if (!myId) return false;
    try {
      const res = await fetch(`/api/profile/${encodeURIComponent(myId)}`, { headers: authHeaders() });
      if (!res.ok) return false;
      const d = await readApiJson(res);
      const stored = (d?.profile ?? null) as Record<string, unknown> | null;
      if (!stored) return false;
      const skip = new Set(["caste_custom", "photo_url", "photo_urls"]);
      const mine = profile as unknown as Record<string, unknown>;
      const keys = Object.keys(mine).filter((k) => {
        if (skip.has(k)) return false;
        const v = mine[k];
        return (typeof v === "string" && v.trim() !== "") || typeof v === "number";
      });
      if (keys.length === 0) return false;
      return keys.every((k) => {
        const a = String(mine[k] ?? "").trim();
        const b = String(stored[k] ?? "").trim();
        return a === b;
      });
    } catch {
      return false;
    }
  };

  const saveProfile = async (): Promise<boolean> => {
    if (loading || readError || !profile.tsap_id) return false;
    setSaving(true);
    setMsg(null);
    let stored = false;
    const profilePayload = { ...profile };
    if (String(profile.caste || "") === OTHER_COMMUNITY_OPTION) {
      const customCaste = String(profile.caste_custom || "").trim();
      if (!customCaste) {
        setMsg({ ok: false, text: T("సమాజం పేరును నమోదు చేయండి", "Enter your community name.") });
        setSaving(false);
        return false;
      }
      profilePayload.caste = customCaste;
    }
    delete profilePayload.caste_custom;
    delete profilePayload.photo_url;
    delete profilePayload.photo_urls;
    // Hold older completion reads while this write is unresolved.
    completionEpoch.current++;
    setRefreshingCompletion(false);
    try {
      const res = await fetch("/api/profile/update", {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ tsap_id: myId, ...profilePayload }),
      });
      const d = await readApiJson(res);
      if (res.ok && validProfileRead(d)) {
        completionEpoch.current++;
        setRefreshingCompletion(false);
        setScore(d.completeness_score);
        setMissing(d.missing_fields);
        setCompletionUnavailable(false);
        setMsg({ ok: true, text: apiDisplayMessage(d, te, te ? "ప్రొఫైల్ వివరాలు అప్‌డేట్ అయ్యాయి." : "Profile details updated.") });
        stored = true;
        setDirty(false);
      } else {
        // Only explicit locale fields from a rejected write explain the failure.
        // A malformed 2xx response is still unconfirmed, not an error reason.
        const reason = !res.ok ? apiDisplayMessage({ detail_en: d?.detail_en, detail_te: d?.detail_te }, te, "") : "";
        const fallback = T("సేవ్ అయిందని నిర్ధారించలేకపోయాం. మీ వివరాలు ఇక్కడే ఉన్నాయి; మళ్లీ ప్రయత్నించండి.", "We could not confirm the save. Your edits are kept here; please retry.");
        setMsg({ ok: false, text: reason ? `${reason} ${T("మీ వివరాలు ఇక్కడే ఉన్నాయి.", "Your edits are kept here.")}` : fallback });
        setCompletionUnavailable(true);
        void refreshCompletion();
      }
    } catch {
      setMsg({ ok: false, text: T("నెట్‌వర్క్ సమస్య. మీ వివరాలు ఇక్కడే ఉన్నాయి; మళ్లీ ప్రయత్నించండి.", "A network error occurred. Your edits are kept here; please retry.") });
      setCompletionUnavailable(true);
      void refreshCompletion();
    }
    setSaving(false);
    return stored;
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    await saveProfile();
  };

  if (loading) {
    return (
      <div className="bg-white rounded-3xl p-8 text-center border border-gold/30 space-y-2">
        <div className="w-8 h-8 border-4 border-maroon border-t-transparent rounded-full animate-spin mx-auto" />
        <div className="text-xs font-bold text-slate-600">{T("ప్రొఫైల్ వివరాలు లోడ్ అవుతున్నాయి…", "Loading profile details…")}</div>
      </div>
    );
  }

  if (readError) return (
    <section className="mv-surface mv-surface__body space-y-3" aria-label={T("ప్రొఫైల్ వివరాలు", "Profile details")}>
      <p role="alert">{T("మీ ప్రొఫైల్ వివరాలు లోడ్ కాలేదు. వివరాలను సవరించే ముందు మళ్లీ ప్రయత్నించండి.", "Your profile details could not be loaded. Retry before editing.")}</p>
      <button type="button" className="min-h-11 rounded-xl border border-maroon px-4 py-2 font-bold text-maroon" onClick={() => void loadProfile()}>{T("మళ్లీ ప్రయత్నించండి", "Retry profile")}</button>
    </section>
  );

  return (
    <div className="space-y-6">
      {/* Profile Completion Progress Card */}
      <div className="bg-gradient-to-r from-amber-50 to-rose-50 border-2 border-gold/50 rounded-3xl p-5 sm:p-6 shadow-sm space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xl"><ChartNoAxesColumn aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span>
              <h2 className="text-base font-black text-slate-900">
                {T("ప్రొఫైల్ పూర్తి స్టేటస్", "Profile completion")} <span className="text-maroon">{score}%</span>
              </h2>
            </div>
            <p className="text-xs text-slate-600 telugu mt-1">
              {T("వివరాలు పూర్తి చేస్తే కుటుంబాలకు మీ ప్రొఫైల్‌ను రివ్యూ చేయడానికి మరింత సమాచారం ఉంటుంది. వెతుకుడు స్థానం లేదా స్పందనలకు హామీ లేదు.", "More complete details help families review your profile. Profile completeness does not guarantee search placement or responses.")}
            </p>
          </div>

          <div className="shrink-0 flex flex-wrap items-center gap-2">
            {/* Recorded-check status sits next to the completeness meter, so the
                two facts are never read as one score. */}
            <TrustBadge
              trust={{ verification_level: (profile?.verification || "none") as "none" | "phone" | "photo" | "id" }}
              completeness={score}
              compact
            />

            <span
              className={`px-3 py-1 rounded-full text-xs font-black ${
                score >= 90 ? "bg-emerald-100 text-emerald-800 border border-emerald-300" : "bg-amber-100 text-amber-900 border border-amber-300"
              }`}
            >
              {score >= 90 ? T("ఎక్కువ వివరాలు జోడించారు", "Profile details added") : T("పూర్తి చేయాల్సినవి ఉన్నాయి", "More details to add")}
            </span>
          </div>
        </div>

        {/* Progress Bar */}
        <div className="w-full bg-slate-200 rounded-full h-3 overflow-hidden">
          <div
            className="h-3 rounded-full transition-all duration-500 bg-gradient-to-r from-[#D4AF37] via-[#A0143A] to-[#7A0C2E]"
            style={{ width: `${score}%` }}
          />
        </div>

        {nextSteps.length > 0 && (
          <div className="bg-white/80 rounded-xl p-3 border border-gold/20 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-bold text-maroon">
                 {T("తదుపరి చర్యలు", "Suggested next steps")}
              </p>
              <span className="text-[10px] font-bold text-slate-500">
                {T(`${nextSteps.length} మిగిలాయి`, `${nextSteps.length} remaining`)}
              </span>
            </div>
            <ul className="flex flex-wrap gap-1.5">
              {nextSteps.map((step) => (
                <li key={step.field}>
                  {step.focusable ? (
                    <button
                      type="button"
                      onClick={() => focusField(step.field)}
                      className="inline-flex min-h-11 items-center gap-1 rounded-full border border-gold/50 bg-amber-50 px-3 py-1.5 text-[11px] font-bold text-maroon transition hover:bg-amber-100"
                    >
                      <span aria-hidden="true"><Pencil aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span>
                      <span>{step.label}</span>
                    </button>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-[11px] font-semibold text-slate-600">
                      <span aria-hidden="true"></span>
                      <span>{step.label}</span>
                    </span>
                  )}
                </li>
              ))}
            </ul>
            <p className="text-[10px] leading-relaxed text-slate-500">
              {T(
                "ఇవి ఐచ్ఛికం. నొక్కితే ఆ ఫీల్డ్ దగ్గరికి వెళ్తుంది; మీరు సేవ్ చేసే వరకు ఏమీ మారదు, ఎవరితోనూ పంచుకోదు.",
                "These are optional. Tapping jumps to that field — nothing changes and nothing is shared until you save.",
              )}
            </p>
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          <Link href="/matches" className="inline-flex min-h-11 items-center rounded-full maroon-gradient px-4 py-2 text-xs font-bold text-white">
            {T("సంబంధాలను వెతకండి →", "Browse matches →")}
          </Link>
          <Link href="/shortlist" className="inline-flex min-h-11 items-center rounded-full border border-maroon/30 px-4 py-2 text-xs font-bold text-maroon">
            {T("నా షార్ట్‌లిస్ట్", "My shortlist")}
          </Link>
          <Link href="/saved-searches" className="inline-flex min-h-11 items-center rounded-full border border-maroon/30 px-4 py-2 text-xs font-bold text-maroon">
            {T("నా సేవ్ చేసిన వెతుకుడులు", "My saved searches")}
          </Link>
          <Link href="/public-preview" className="inline-flex min-h-11 items-center rounded-full border border-maroon/30 px-4 py-2 text-xs font-bold text-maroon">
            {T("పబ్లిక్ ప్రివ్యూ", "Public preview")}
          </Link>
          <Link href="/safety" className="inline-flex min-h-11 items-center rounded-full border border-maroon/30 px-4 py-2 text-xs font-bold text-maroon">
            {T("భద్రతా మార్గదర్శిని", "Safety guide")}
          </Link>
        </div>
      </div>

      <ProfileReviewPanel tsapId={myId} te={te} onSave={saveProfile} verifySaved={verifySaved} />

      {msg && <div ref={feedbackRef} tabIndex={-1} role={msg.ok ? "status" : "alert"} aria-live={msg.ok ? "polite" : "assertive"}><Msg m={msg} /></div>}

      {/* Edit Form */}
      <form onSubmit={handleSave} className="bg-white rounded-3xl p-5 sm:p-7 border border-gold/30 shadow-md space-y-6">
        {/* 1. Basic Info */}
        <div className="space-y-4">
          <h3 className="text-sm font-black text-maroon uppercase tracking-wider border-b border-slate-100 pb-2 flex items-center gap-2">
            <span><UserRound aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{T("ప్రాథమిక వివరాలు", "Basic information")}</span>
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
            <div>
              <label htmlFor="me-full_name" className="font-bold text-slate-800 block mb-1">{T("పూర్తి పేరు", "Full name")}:</label>
              <input id={`me-full_name`}
                type="text"
                value={profile.full_name || ""}
                onChange={(e) => setField("full_name", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-dob" className="font-bold text-slate-800 block mb-1">{T("పుట్టిన తేదీ", "Date of birth")}:</label>
              <input id={`me-dob`}
                type="date"
                value={profile.dob ? String(profile.dob).slice(0, 10) : ""}
                onChange={(e) => setField("dob", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-height" className="font-bold text-slate-800 block mb-1">{T("ఎత్తు", "Height")}:</label>
              <select id={`me-height`}
                value={profile.height || ""}
                onChange={(e) => setField("height", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి", "Select…")}</option>
                {HEIGHTS.map((h) => (
                  <option key={h} value={h}>
                    {heightLabel(h, te)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="me-marital_status" className="font-bold text-slate-800 block mb-1">{te ? "వైవాహిక స్టేటస్" : "Marital status"}:</label>
              <select id={`me-marital_status`}
                value={profile.marital_status || ""}
                onChange={(e) => setField("marital_status", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                <option value="Pelli Kaledu">{T("పెళ్లి కాలేదు", "Never married")}</option>
                <option value="Divorced">{T("విడాకులు", "Divorced")}</option>
                <option value="Widow">{T("వితంతువు", "Widow")}</option>
                <option value="Widower">{T("భార్య మరణించారు", "Widower")}</option>
              </select>
            </div>
          </div>
        </div>

        {/* 2. Caste & Horoscope */}
        <div className="space-y-4">
          <h3 className="text-sm font-black text-maroon uppercase tracking-wider border-b border-slate-100 pb-2 flex items-center gap-2">
            <span></span> <span>{T("కులం & జ్యోతిషం", "Community and astrology")}</span>
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
            <div>
              <label className="font-bold text-slate-800 block mb-1">{T("కులం / సమాజం", "Community")}:</label>
              <select aria-label={te ? "సమాజం" : "Community"}
                value={casteSelectValue}
                onChange={(e) => {
                  const next = e.target.value;
                  if (next === OTHER_COMMUNITY_OPTION) {
                    setField("caste", next);
                    setField("caste_custom", customCasteValue);
                  } else {
                    setField("caste", next);
                    setField("caste_custom", "");
                  }
                }}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి", "Select…")}</option>
                {CASTES.map((c) => (
                  <option key={c} value={c}>
                    {c === OTHER_COMMUNITY_OPTION ? c : te ? `${CASTE_TELUGU[c] || c} (${c})` : c}
                  </option>
                ))}
              </select>
              {casteSelectValue === OTHER_COMMUNITY_OPTION && (
                <input
                  type="text"
                  value={customCasteValue}
                  onChange={(e) => {
                    setField("caste", OTHER_COMMUNITY_OPTION);
                    setField("caste_custom", e.target.value.slice(0, 100));
                  }}
                  placeholder={T("సమాజం పేరు నమోదు చేయండి", "Enter your community name")}
                  maxLength={100}
                  className="mt-2 w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
                  aria-label={te ? "మీరు చెప్పే సమాజం పేరు" : "Self-described community name"}
                />
              )}
            </div>
            <div>
              <label htmlFor="me-sub_caste" className="font-bold text-slate-800 block mb-1">{T("ఉపకులం", "Sub-community")}:</label>
              <input id={`me-sub_caste`}
                type="text"
                value={profile.sub_caste || ""}
                onChange={(e) => setField("sub_caste", e.target.value)}
                placeholder={T("ఉపకులం", "Sub-community")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-gothram" className="font-bold text-slate-800 block mb-1">{T("గోత్రం", "Gothram")}:</label>
              <input id={`me-gothram`}
                type="text"
                value={profile.gothram || ""}
                onChange={(e) => setField("gothram", e.target.value)}
                placeholder={T("గోత్రం", "Gothram")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-star" className="font-bold text-slate-800 block mb-1">{T("నక్షత్రం", "Nakshatram")}:</label>
              <select id={`me-star`}
                value={profile.star || ""}
                onChange={(e) => setField("star", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("నక్షత్రం ఎంచుకోండి", "Select nakshatram")}</option>
                {NAKSHATRAS.map((st) => (
                  <option key={st.en} value={st.en}>
                    {te ? ` ${st.te} (${st.en})` : ` ${st.en}`}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="me-rasi" className="font-bold text-slate-800 block mb-1">{T("రాశి", "Rasi")}:</label>
              <select id={`me-rasi`}
                value={profile.rasi || ""}
                onChange={(e) => setField("rasi", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("రాశి ఎంచుకోండి", "Select rasi")}</option>
                {RASIS.map((r) => (
                  <option key={r.en} value={r.en}>
                    {te ? `${r.te} (${r.en})` : r.en}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="me-dosham" className="font-bold text-slate-800 block mb-1">{T("కుజ దోషం (సభ్యుడు నమోదు చేసినది)", "Manglik / dosham (member-entered reference)")}:</label>
              <select id={`me-dosham`}
                value={profile.dosham || ""}
                onChange={(e) => setField("dosham", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి / తెలియదు", "Select / unknown")}</option>
                <option value="No">{T("లేదు", "No dosham")}</option>
                <option value="Yes">{T("కుజ దోషం కలదు", "Manglik")}</option>
                <option value="Partial">{T("పాక్షిక దోషం", "Partial")}</option>
              </select>
            </div>
          </div>
        </div>

        {/* 3. Education & Career */}
        <div className="space-y-4">
          <h3 className="text-sm font-black text-maroon uppercase tracking-wider border-b border-slate-100 pb-2 flex items-center gap-2">
            <span><BriefcaseBusiness aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{T("చదువు & ఉద్యోగం", "Education and career")}</span>
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
            <div>
              <label htmlFor="me-education" className="font-bold text-slate-800 block mb-1">{T("విద్యార్హత", "Education")}:</label>
              <select id={`me-education`}
                value={profile.education || ""}
                onChange={(e) => setField("education", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి", "Select…")}</option>
                {EDUCATIONS.map((e) => (
                  <option key={e} value={e}>
                    {e}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="me-education_detail" className="font-bold text-slate-800 block mb-1">{T("విద్య వివరాలు", "Education details")}:</label>
              <input id="me-education_detail" type="text" maxLength={120} value={profile.education_detail || ""} onChange={(e) => setField("education_detail", e.target.value)} className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon" />
            </div>
            <div>
              <label htmlFor="me-work_type" className="font-bold text-slate-800 block mb-1">{T("పని రకం", "Work type")}:</label>
              <select id="me-work_type" value={profile.work_type || ""} onChange={(e) => setField("work_type", e.target.value)} className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon">
                <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                {workTypesForGender(profile.gender).map((type) => <option key={type.en} value={type.en}>{te ? type.te : type.en}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="me-job" className="font-bold text-slate-800 block mb-1">{T("ఉద్యోగం / హోదా", "Occupation / job title")}:</label>
              <input id={`me-job`}
                type="text"
                value={profile.job || ""}
                onChange={(e) => setField("job", e.target.value)}
                placeholder={T("ఉదా: సాఫ్ట్‌వేర్ ఇంజినీర్", "e.g. Software Engineer")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-company" className="font-bold text-slate-800 block mb-1">{T("కంపెనీ", "Company / employer")}:</label>
              <input id={`me-company`}
                type="text"
                value={profile.company || ""}
                onChange={(e) => setField("company", e.target.value)}
                placeholder={T("ఉదా: TCS, ప్రభుత్వం, వ్యాపారం", "e.g. TCS, government, business")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-salary" className="font-bold text-slate-800 block mb-1">{T("వార్షిక వేతనం", "Annual salary")}:</label>
              <select id={`me-salary`}
                value={profile.salary || ""}
                onChange={(e) => setField("salary", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి", "Select…")}</option>
                {SALARIES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="me-work_location" className="font-bold text-slate-800 block mb-1">{T("పని చేసే నగరం", "Work location")}:</label>
              <input id={`me-work_location`}
                type="text"
                value={profile.work_location || ""}
                onChange={(e) => setField("work_location", e.target.value)}
                placeholder={T("ఉదా: హైదరాబాద్", "e.g. Hyderabad")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-district" className="font-bold text-slate-800 block mb-1">{T("జిల్లా", "District")}:</label>
              <input id={`me-district`}
                type="text"
                value={profile.district || ""}
                onChange={(e) => setField("district", e.target.value)}
                placeholder={T("ఉదా: వరంగల్, గుంటూరు", "e.g. Warangal, Guntur")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
          </div>
        </div>

        {/* 4. Family & Physical Details */}
        <div className="space-y-4">
          <h3 className="text-sm font-black text-maroon uppercase tracking-wider border-b border-slate-100 pb-2 flex items-center gap-2">
            <span><Users aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></span> <span>{T("కుటుంబ వివరాలు & శారీరక లక్షణాలు", "Family and physical details")}</span>
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
            <div>
              <label htmlFor="me-father_name" className="font-bold text-slate-800 block mb-1">{T("తండ్రి పేరు & వృత్తి", "Father’s name and occupation")}:</label>
              <input id={`me-father_name`}
                type="text"
                value={profile.father_name || ""}
                onChange={(e) => setField("father_name", e.target.value)}
                placeholder={T("తండ్రి పేరు", "Father’s name")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-father_occupation" className="font-bold text-slate-800 block mb-1">{T("తండ్రి వృత్తి", "Father's occupation")}:</label>
              <input id="me-father_occupation" type="text" maxLength={60} value={profile.father_occupation || ""} onChange={(e) => setField("father_occupation", e.target.value)} className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon" />
            </div>
            <div>
              <label htmlFor="me-mother_name" className="font-bold text-slate-800 block mb-1">{T("తల్లి పేరు & వృత్తి", "Mother’s name and occupation")}:</label>
              <input id={`me-mother_name`}
                type="text"
                value={profile.mother_name || ""}
                onChange={(e) => setField("mother_name", e.target.value)}
                placeholder={T("తల్లి పేరు", "Mother’s name")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-native_place" className="font-bold text-slate-800 block mb-1">{T("సొంత ఊరు", "Native place")}:</label>
              <input id={`me-native_place`}
                type="text"
                value={profile.native_place || ""}
                onChange={(e) => setField("native_place", e.target.value)}
                placeholder={T("సొంత ఊరు", "Native place")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-brothers" className="font-bold text-slate-800 block mb-1">{T("అన్నదమ్ములు", "Brothers")}:</label>
              <input id={`me-brothers`}
                type="text"
                value={profile.brothers ?? ""}
                onChange={(e) => setField("brothers", e.target.value)}
                placeholder={T("ఉదా: 1 (వివాహితుడు)", "e.g. 1 (married)")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-sisters" className="font-bold text-slate-800 block mb-1">{T("అక్కచెల్లెళ్లు", "Sisters")}:</label>
              <input id={`me-sisters`}
                type="text"
                value={profile.sisters ?? ""}
                onChange={(e) => setField("sisters", e.target.value)}
                placeholder={T("ఉదా: 1", "e.g. 1")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-house_name" className="font-bold text-slate-800 block mb-1">{T("ఇంటిపేరు", "House / family name")}:</label>
              <input id={`me-house_name`}
                type="text"
                value={profile.house_name ?? ""}
                onChange={(e) => setField("house_name", e.target.value)}
                placeholder={T("ఉదా: పెండోట", "e.g. Pendota")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-properties" className="font-bold text-slate-800 block mb-1">{T("స్థిరాస్తులు / భూములు", "Property / land")}:</label>
              <input id={`me-properties`}
                type="text"
                value={profile.properties ?? ""}
                onChange={(e) => setField("properties", e.target.value)}
                placeholder={T("ఉదా: 3 ఎకరాలు", "e.g. 3 acres")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-contact_person" className="font-bold text-slate-800 block mb-1">{T("సంప్రదించవలసిన వ్యక్తి", "Contact person")}:</label>
              <input id={`me-contact_person`}
                type="text"
                value={profile.contact_person ?? ""}
                onChange={(e) => setField("contact_person", e.target.value)}
                placeholder={T("ఉదా: రామారావు, 98480 00000", "e.g. Rama Rao, 98480 00000")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-address" className="font-bold text-slate-800 block mb-1">{T("చిరునామా", "Address")}:</label>
              <input id={`me-address`}
                type="text"
                value={profile.address ?? ""}
                onChange={(e) => setField("address", e.target.value)}
                placeholder={T("ఇంటి నంబర్, వీధి, ఊరు", "Door number, street, town")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-islamic_sect" className="font-bold text-slate-800 block mb-1">{T("శాఖ (సున్నీ, షియా…)", "Sect (Sunni, Shia…)")}:</label>
              <input id={`me-islamic_sect`}
                type="text"
                value={profile.islamic_sect ?? ""}
                onChange={(e) => setField("islamic_sect", e.target.value)}
                placeholder={T("ఉదా: సున్నీ", "e.g. Sunni")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-islamic_jamath" className="font-bold text-slate-800 block mb-1">{T("జమాత్", "Jamat")}:</label>
              <input id={`me-islamic_jamath`}
                type="text"
                value={profile.islamic_jamath ?? ""}
                onChange={(e) => setField("islamic_jamath", e.target.value)}
                placeholder={T("ఉదా: జమాత్", "e.g. Jamat")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-namaz_status" className="font-bold text-slate-800 block mb-1">{T("నమాజ్ / దీన్ ఆచరణ", "Prayer / faith practice")}:</label>
              <input id={`me-namaz_status`}
                type="text"
                value={profile.namaz_status ?? ""}
                onChange={(e) => setField("namaz_status", e.target.value)}
                placeholder={T("ఉదా: రోజుకు ఐదు సార్లు", "e.g. five times daily")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-christian_denomination" className="font-bold text-slate-800 block mb-1">{T("క్రైస్తవ తెగ", "Christian denomination")}:</label>
              <input id={`me-christian_denomination`}
                type="text"
                value={profile.christian_denomination ?? ""}
                onChange={(e) => setField("christian_denomination", e.target.value)}
                placeholder={T("ఉదా: లూథరన్", "e.g. Lutheran")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-church_name" className="font-bold text-slate-800 block mb-1">{T("చర్చి పేరు", "Church name")}:</label>
              <input id={`me-church_name`}
                type="text"
                value={profile.church_name ?? ""}
                onChange={(e) => setField("church_name", e.target.value)}
                placeholder={T("ఉదా: సెయింట్ పాల్ చర్చి", "e.g. St. Paul's Church")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            <div>
              <label htmlFor="me-complexion" className="font-bold text-slate-800 block mb-1">{T("వర్ణం", "Complexion")}:</label>
              <select id={`me-complexion`}
                value={profile.complexion || ""}
                onChange={(e) => setField("complexion", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                <option value="Very Fair">{T("చాలా తెల్లని", "Very fair")}</option>
                <option value="Fair">{T("తెల్లని", "Fair")}</option>
                <option value="Wheatish">{T("గోధుమ రంగు", "Wheatish")}</option>
                <option value="Dark">{T("ముదురు", "Dark")}</option>
              </select>
            </div>
            <div>
              <label htmlFor="me-family_type" className="font-bold text-slate-800 block mb-1">{T("కుటుంబ రకం", "Family type")}:</label>
              <select id={`me-family_type`}
                value={profile.family_type || ""}
                onChange={(e) => setField("family_type", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                <option value="Nuclear">{T("చిన్న కుటుంబం", "Nuclear family")}</option>
                <option value="Joint">{T("ఉమ్మడి కుటుంబం", "Joint family")}</option>
              </select>
            </div>
            <div>
              <label htmlFor="me-family_status" className="font-bold text-slate-800 block mb-1">{T("కుటుంబ స్థాయి", "Family financial status")}:</label>
              <select id={`me-family_status`}
                value={profile.family_status || ""}
                onChange={(e) => setField("family_status", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                <option value="Middle Class">{T("మధ్యతరగతి", "Middle class")}</option>
                <option value="Upper Middle Class">{T("ఎగువ మధ్యతరగతి", "Upper-middle class")}</option>
                <option value="Rich / Affluent">{T("శ్రీమంతులు / ఉన్నత వర్గం", "Affluent")}</option>
              </select>
            </div>
            <div>
              <label htmlFor="me-mother_tongue" className="font-bold text-slate-800 block mb-1">{T("మాతృభాష", "Mother tongue")}:</label>
              <input id={`me-mother_tongue`}
                type="text"
                value={profile.mother_tongue || ""}
                onChange={(e) => setField("mother_tongue", e.target.value)}
                placeholder={T("మీ మాతృభాష నమోదు చేయండి", "Enter your mother tongue")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon"
              />
            </div>
            {profile.marital_status && !isNeverMarriedStatus(profile.marital_status) && (
              <div>
                <label htmlFor="me-children" className="font-bold text-slate-800 block mb-1">{T("పిల్లలు", "Children")}:</label>
                <select id="me-children"
                  value={profile.children || ""}
                  onChange={(e) => setField("children", e.target.value)}
                  className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
                >
                  <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                  {CHILDREN_OPTIONS.map((count) => (
                    <option key={count} value={count}>{count === "None" ? T("పిల్లలు లేరు", "No children") : T(`${count} పిల్లలు`, `${count} ${count === "1" ? "child" : "children"}`)}</option>
                  ))}
                </select>
              </div>
            )}
            <div>
              <label htmlFor="me-physical_status" className="font-bold text-slate-800 block mb-1">{T("శారీరక స్టేటస్ (ఐచ్ఛికం)", "Physical status (optional)")}:</label>
              <select id="me-physical_status"
                value={profile.physical_status || ""}
                onChange={(e) => setField("physical_status", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                <option value="Normal">{T("సాధారణం", "Normal")}</option>
                <option value="Physically Challenged">{T("దివ్యాంగులు", "Physically challenged")}</option>
              </select>
            </div>
            <div>
              <label htmlFor="me-profile_for" className="font-bold text-slate-800 block mb-1">{T("ఈ ప్రొఫైల్ ఎవరు చేర్చారు (ఐచ్ఛికం)", "This profile is listed by (optional)")}:</label>
              <select id="me-profile_for"
                value={profile.profile_for || ""}
                onChange={(e) => setField("profile_for", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                <option value="Self">{T("నా కోసం నేనే", "Myself")}</option>
                <option value="Parents">{T("తల్లిదండ్రులు", "Parents")}</option>
              </select>
              <p className="mt-1 text-[11px] text-slate-500">{T("ఎంచుకుంటే ఇది మీ పబ్లిక్ ప్రొఫైల్‌లో కనిపిస్తుంది.", "If selected, this is shown on your public profile.")}</p>
            </div>
            <div>
              <label htmlFor="me-diet" className="font-bold text-slate-800 block mb-1">{T("ఆహారపు అలవాటు (ఐచ్ఛికం)", "Diet (optional)")}:</label>
              <select id="me-diet"
                value={profile.diet || ""}
                onChange={(e) => setField("diet", e.target.value)}
                className="w-full p-2.5 border border-slate-200 rounded-xl bg-white focus:outline-none focus:border-maroon"
              >
                <option value="">{T("ఎంచుకోండి / తెలియజేయలేదు", "Select / not specified")}</option>
                <option value="Vegetarian">{T("శాఖాహారం", "Vegetarian")}</option>
                <option value="Non-Vegetarian">{T("మాంసాహారం", "Non-vegetarian")}</option>
              </select>
              <p className="mt-1 text-[11px] text-slate-500">{T("ఎంచుకుంటే ఇది మీ పబ్లిక్ ప్రొఫైల్‌లో కనిపిస్తుంది; భాగస్వామి ప్రాధాన్యతలతో పోల్చడానికి యూజ్ అవుతుంది.", "If selected, this is shown on your public profile and used to compare against partner preferences.")}</p>
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <label htmlFor="me-expectations" className="font-bold text-slate-800 block mb-1">{T("భాగస్వామి నుంచి కోరుకునేవి", "Partner expectations")}:</label>
              <textarea id={`me-expectations`}
                rows={2}
                value={profile.expectations || ""}
                onChange={(e) => setField("expectations", e.target.value)}
                placeholder={T("మీరు కోరుకునే భాగస్వామి విద్య, వృత్తి, వ్యక్తిత్వం మరియు అలవాట్ల గురించి రాయండి…", "Describe your preferred partner’s education, occupation, personality, and lifestyle…")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon telugu"
              />
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <div id="me-photo_url" tabIndex={-1} className="rounded-2xl focus:outline-none focus:ring-2 focus:ring-maroon">
                <PhotoFlow tsapId={myId} onUploaded={() => refreshCompletion()} />
                {completionUnavailable && <div className="mt-3 space-y-2 rounded-xl border border-amber-300 bg-amber-50 p-3">
                  <p role={saving || (msg && !msg.ok) ? "status" : "alert"} className="text-sm text-amber-950">{T("పూర్తి స్టేటస్‌ని మళ్లీ తనిఖీ చేయలేకపోయాం. పైన చివరిగా నిర్ధారించిన స్టేటస్ కనిపిస్తోంది; మీరు సేవ్ చేయని వివరాలు అలాగే ఉన్నాయి.", "We could not refresh profile completion. The last confirmed completion is shown above; your unsaved edits are kept.")}</p>
                  <button type="button" disabled={refreshingCompletion || saving} onClick={() => void refreshCompletion()} className="min-h-11 rounded-xl border border-maroon px-4 py-2 text-sm font-bold text-maroon disabled:opacity-50">{refreshingCompletion ? T("తనిఖీ చేస్తున్నాం…", "Checking…") : T("పూర్తి స్టేటస్‌ని మళ్లీ తనిఖీ చేయండి", "Retry profile completion")}</button>
                </div>}
              </div>
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <label htmlFor="me-about_myself" className="font-bold text-slate-800 block mb-1">{T("నా గురించి", "About me")}:</label>
              <textarea id={`me-about_myself`}
                rows={3}
                value={profile.about_myself || ""}
                onChange={(e) => setField("about_myself", e.target.value)}
                placeholder={T("మీ కుటుంబం, వ్యక్తిత్వం మరియు అంచనాల గురించి క్లుప్తంగా రాయండి…", "Briefly describe your family, personality, and expectations…")}
                className="w-full p-2.5 border border-slate-200 rounded-xl focus:outline-none focus:border-maroon telugu"
              />
            </div>
          </div>
        </div>

        {/* Save Button */}
        <div className="pt-2 flex items-center justify-between border-t border-slate-100">
          <span className="text-xs text-slate-500 font-medium">{T("సేవ్ చేసిన తర్వాత మీ వివరాలు నవీకరించబడతాయి; వెతుకుడు స్థానం లేదా స్పందనలకు హామీ లేదు.", "Saving updates your details; it does not guarantee search placement or responses.")}</span>
          <button
            type="submit"
            disabled={saving}
            className="px-8 py-3 rounded-2xl gold-gradient text-maroon text-xs sm:text-sm font-black shadow-md hover:brightness-105 transition flex items-center gap-2 disabled:opacity-50"
          >
            {saving ? (te ? "సేవ్ అవుతోంది…" : "Saving…") : te ? "మార్పులను సేవ్ చేయండి" : "Save changes"}
          </button>
        </div>
      </form>
    </div>
  );
}

/* ----------------  STREAK ---------------- */
function StreakPanel({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [st, setSt] = useState<Row | null>(null);
  const [msg, setMsgState] = useState<{ ok: boolean; text: string } | null>(null);
  // A save that finishes after a language toggle still holds the old render's closure and
  // would compose its note in the old language. Each render's setMsg drops a non-empty
  // note when the live language has moved on.
  const liveLang = useRef(lang);
  useEffect(() => { liveLang.current = lang; }, [lang]);
  const setMsg = useCallback((m: { ok: boolean; text: string } | null) => { if (m && lang !== liveLang.current) return; setMsgState(m); }, [lang]);
  // The bonus claim note is composed in the language active at click time; an in-place
  // toggle leaves it behind, so clear it like the other /me save feedback.
  useEffect(() => { setMsg(null); }, [lang, setMsg]);
  const [busy, setBusy] = useState(false);
  const [read, setRead] = useState<"loading" | "ready" | "error">("loading");
  const epoch = useRef(0);
  const load = useCallback(async () => {
    const current = ++epoch.current; setRead("loading");
    const { ok, data } = await apiGet<Row>(`/api/streak/${encodeURIComponent(myId)}`);
    if (current !== epoch.current) return;
    if (!ok || !data || data.tsap_id !== myId || data.success !== true || ![data.count, data.best, data.next_bonus].every(n => Number.isSafeInteger(n) && n >= 0) || typeof data.claimed_today !== "boolean") { setSt(null); setRead("error"); return; }
    setSt(data); setRead("ready");
  }, [myId]);
  useEffect(() => {
    void load();
    return () => { epoch.current++; };
  }, [load]);
  const claim = async () => {
    if (read !== "ready") return;
    setBusy(true);
    const { ok, data, errorTelugu } = await apiPost<Row>("/api/streak/claim", { tsap_id: myId });
    setBusy(false);
    if (ok && data?.success) {
      setMsg({ ok: true, text: apiDisplayMessage(data, te, te ? "రోజువారీ బోనస్ తీసుకున్నారు." : "Daily bonus claimed.") });
      void load();
    } else setMsg({ ok: false, text: apiDisplayMessage(data, te, errorTelugu || (te ? "మళ్లీ ప్రయత్నించండి." : "Please try again.")) });
  };
  return (
    <section className="mv-surface mv-surface__body text-center">
      <p className="text-5xl"><Flame aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></p>
      <p className="mt-2 text-4xl font-extrabold text-[#7A0C2E]">{st?.count ?? "—"}</p>
      <p className="text-[12px] text-slate-500">{te ? "రోజుల స్ట్రీక్" : "day streak"}</p>
      <div className="mt-3 flex flex-wrap justify-center gap-3 text-[12px]">
        <span className="rounded-full bg-amber-50 border border-amber-300 px-3 py-1"> {te ? "మాక్స్" : "Best"}: {st?.best ?? "—"}</span>
        <span className="rounded-full bg-emerald-50 border border-emerald-300 px-3 py-1"> {te ? "నెక్స్ట్" : "Next"}: +{st?.next_bonus ?? "?"} {te ? "క్రెడిట్‌లు" : "credits"}</span>
      </div>
      {read !== "ready" && <div className="mt-3 space-y-2"><p role={read === "error" ? "alert" : "status"} className="text-sm text-slate-600">{read === "error" ? (te ? "స్ట్రీక్ వివరాలు లోడ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Streak status could not be loaded. Please retry.") : (te ? "స్ట్రీక్ వివరాలు లోడ్ అవుతున్నాయి…" : "Loading streak status…")}</p>{read === "error" && <button type="button" className="min-h-11 rounded-xl border border-maroon px-4 py-2 font-bold text-maroon" onClick={() => void load()}>{te ? "స్ట్రీక్ వివరాలు మళ్లీ లోడ్ చేయండి" : "Retry streak status"}</button>}</div>}
      <button type="button"
        onClick={() => void claim()}
        disabled={read !== "ready" || busy || !!st?.claimed_today}
        className="mt-4 rounded-2xl bg-[#7A0C2E] px-6 py-3 text-sm font-bold text-white disabled:opacity-50"
      >
        {st?.claimed_today ? (te ? "ఈరోజు క్లెయిమ్ చేశారు" : "Claimed today") : busy ? (te ? "లోడ్ అవుతోంది…" : "Working…") : te ? "రోజువారీ బోనస్ పొందండి" : "Claim daily bonus"}
      </button>
      <Msg m={msg} />
    </section>
  );
}

/* ----------------  UNLOCKS ---------------- */
function UnlocksPanel({ myId }: { myId: string }) {
  const { lang } = useLang(); const te = lang === "te";
  const [list, setList] = useState<Row[]>([]);
  const [read, setRead] = useState<"loading" | "ready" | "error">("loading");
  const epoch = useRef(0);
  const load = useCallback(async () => {
    const current = ++epoch.current; setRead("loading");
    const result = await apiGet<Row>(`/api/unlocks/${encodeURIComponent(myId)}`);
    if (current !== epoch.current) return;
    const data = result.data;
    if (!result.ok || !data || data.viewer_id !== myId || !Array.isArray(data.profiles) || !Number.isSafeInteger(data.count) || data.count !== data.profiles.length ||
        !data.profiles.every((row: Row) => row && typeof row.tsap_id === "string" && !!row.tsap_id.trim() && row.via === "mutual_consent" && typeof row.unlocked_at === "string")) { setList([]); setRead("error"); return; }
    setList(data.profiles); setRead("ready");
  }, [myId]);
  useEffect(() => { void load(); return () => { epoch.current++; }; }, [load]);
  return <section className="mv-surface mv-surface__body">
    <h2 className="text-base font-extrabold text-[#7A0C2E]">{te ? "మీరు అన్‌లాక్ చేసిన profiles" : "Your unlocked profiles"}</h2>
    {read !== "ready" ? <div className="mt-3 space-y-2"><p role={read === "error" ? "alert" : "status"} className="text-sm text-slate-600">{read === "error" ? (te ? "అన్‌లాక్ వివరాలు లోడ్ కాలేదు. ఇది ఖాళీ రిజల్ట్ కాదు." : "Unlock history could not be loaded. This is not an empty result.") : (te ? "అన్‌లాక్ వివరాలు లోడ్ అవుతున్నాయి…" : "Loading unlock history…")}</p>{read === "error" && <button type="button" className="min-h-11 rounded-xl border border-maroon px-4 py-2 font-bold text-maroon" onClick={() => void load()}>{te ? "అన్‌లాక్ వివరాలు మళ్లీ లోడ్ చేయండి" : "Retry unlock history"}</button>}</div>
    : list.length === 0 ? <p className="mt-3 text-sm text-slate-500">{te ? "ఇంకా ఏ profile ని unlock చేయలేదు." : "No unlocked profiles yet."}</p>
    : <div className="mt-3 divide-y divide-slate-100">{list.map(u => <div key={u.tsap_id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"><span className="font-bold text-slate-800">{u.tsap_id}</span><span className="text-xs text-slate-500">{u.unlocked_at || (te ? "ఇటీవల" : "Recently")}</span></div>)}</div>}
  </section>;
}

/* ----------------  BOOST ---------------- */
function BoostPanel({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [packs, setPacks] = useState<Row[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);

  useEffect(() => {
    apiGet<Row>("/api/boost/packs").then((result) => {
      const rows = Array.isArray(result.data) ? result.data : (result.data as any)?.packs;
      if (result.ok && Array.isArray(rows)) setPacks(rows);
      else setLoadError(true);
    }).catch(() => setLoadError(true)).finally(() => setLoading(false));
  }, []);

  return (
    <section className="mv-surface mv-surface__body min-w-0 space-y-4 text-center sm:!p-5">
      <div className="text-4xl" aria-hidden="true"><Zap aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></div>
      <h2 className="text-base font-extrabold text-[#7A0C2E]">{te ? "ప్రొఫైల్ ప్రచారం" : "Profile promotion"}</h2>
      <p className="mx-auto max-w-xl text-xs leading-relaxed text-slate-600">
        {te ? "ఎంచుకున్న కాలానికి బూస్ట్ కొనండి. చెల్లింపు వెరిఫై అయ్యాక మాత్రమే పని చేస్తుంది." : "Choose a promotion duration. The boost is activated only after payment is verified."}
      </p>
      {loading ? <p className="text-sm text-slate-500" role="status">{te ? "ప్యాక్‌లను లోడ్ చేస్తున్నాం…" : "Loading packs…"}</p> : null}
      {loadError ? <p className="text-sm text-rose-700" role="alert">{te ? "ఇప్పుడు ప్యాక్‌లు లోడ్ కాలేదు." : "Promotion packs could not be loaded."}</p> : null}
      {!loading && !loadError && packs.length === 0 ? <p className="text-sm text-slate-500">{te ? "ప్యాక్‌లు అందుబాటులో లేవు." : "No packs are currently available."}</p> : null}
      {packs.length > 0 && (
        <div className="grid min-w-0 grid-cols-1 gap-3 pt-1 sm:grid-cols-2">
          {packs.map((pack) => (
            <div key={pack.code} className="min-w-0 space-y-3 rounded-2xl border border-gold/40 p-3 text-left">
              <div className="min-w-0">
                <div className="break-words text-sm font-bold text-maroon">{pack.label || pack.code}</div>
                <div className="mt-1 font-mono text-xs text-slate-500">{pack.days} {te ? "రోజులు" : "days"} · ₹{pack.price}</div>
              </div>
              <PayBox planCode={pack.code} price={Number(pack.price)} label={te ? "బూస్ట్ ప్యాక్" : "Boost pack"} purpose="boost" tsapId={myId} />
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

/* ----------------  VOICE ---------------- */
function VoicePanel({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [uploading, setUploading] = useState(false);
  const [msg, setMsgState] = useState<{ ok: boolean; text: string } | null>(null);
  // Voice privacy: private-by-default (owner + staff only). The toggle opts in to
  // letting approved matches hear the intro. State comes from the owner-only
  // voice_private flag on GET /api/voice/{tsap_id}.
  const [voicePrivate, setVoicePrivate] = useState<boolean | null>(null);
  const [toggling, setToggling] = useState(false);
  useEffect(() => {
    let active = true;
    fetch(`/api/voice/${encodeURIComponent(myId)}`, { headers: authHeaders(false, false), credentials: "same-origin" })
      .then((r) => readApiJson(r))
      .then((d) => { if (active && d && d.success && typeof d.voice_private === "boolean") setVoicePrivate(d.voice_private); })
      .catch(() => {});
    return () => { active = false; };
  }, [myId]);
  const toggleVoicePrivacy = async () => {
    if (voicePrivate === null || toggling) return;
    setToggling(true); setMsg(null);
    try {
      const res = await fetch("/api/profile/update", {
        method: "POST",
        headers: authHeaders(),
        credentials: "same-origin",
        body: JSON.stringify({ tsap_id: myId, voice_private: !voicePrivate }),
      });
      const d = await readApiJson(res);
      if (res.ok && d && d.success) {
        setVoicePrivate(!voicePrivate);
        setMsg({ ok: true, text: !voicePrivate
          ? (te ? "వాయిస్ ఇప్పుడు PRIVATE - మీరు + staff మాత్రమే వినగలరు." : "Voice intro is now PRIVATE - only you and authorized staff can hear it.")
          : (te ? "ఇప్పుడు లాగిన్ అయిన సభ్యులు మీ వాయిస్ పరిచయం వినగలరు (మీ ఫోటో ఎంపికను బట్టి ఎంచుకున్న వారు మాత్రమే)." : "Signed-in members can now hear your voice intro - only the people you chose, if your photo is set to chosen people.") });
      } else {
        setMsg({ ok: false, text: apiDisplayMessage(d, te, te ? "సెట్టింగ్ మార్చలేకపోయాం. మళ్లీ ప్రయత్నించండి." : "The setting could not be changed. Please try again.") });
      }
    } catch {
      setMsg({ ok: false, text: te ? "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి." : "A network error occurred. Please try again." });
    }
    setToggling(false);
  };
  // Same rule as the other /me panels: the note is composed in the language active when the
  // upload finishes, and the header toggle swaps the document in place. Drop the note on a
  // toggle, and drop a late note from an upload that started before it.
  const liveLang = useRef(lang);
  useEffect(() => { liveLang.current = lang; }, [lang]);
  const setMsg = useCallback((m: { ok: boolean; text: string } | null) => { if (m && lang !== liveLang.current) return; setMsgState(m); }, [lang]);
  useEffect(() => { setMsg(null); }, [lang, setMsg]);

  const handleVoiceUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try { document.documentElement.dataset.langBusy = "1"; } catch { /* ignore */ }
    const fd = new FormData();
    fd.append("tsap_id", myId);
    fd.append("file", file);
    try {
      const res = await fetch("/api/voice/upload", {
        method: "POST",
        headers: authHeaders(false, false),
        credentials: "same-origin",
        body: fd,
      });
      const d = await readApiJson(res);
      if (res.ok && d.success) setMsg({ ok: true, text: te ? "వాయిస్ బయోడేటా అప్‌లోడ్ అయింది!" : "Voice bio uploaded successfully." });
      else setMsg({ ok: false, text: apiDisplayMessage(d, te, te ? "అప్‌లోడ్ ఫెయిల్ అయింది. మళ్లీ ప్రయత్నించండి." : "Upload failed. Please try again.") });
    } catch {
      setMsg({ ok: false, text: te ? "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి." : "A network error occurred. Please try again." });
    }
    setUploading(false);
    try { delete document.documentElement.dataset.langBusy; } catch { /* ignore */ }
  };

  return (
    <section className="mv-surface mv-surface__body space-y-3 text-center">
      <div className="text-4xl"><Mic aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></div>
      <h2 className="text-base font-extrabold text-[#7A0C2E]">{te ? "వాయిస్ బయోడేటా" : "Voice bio"}</h2>
      <p className="text-xs text-slate-600">{te ? "ఆడియో బయోడేటాను అప్‌లోడ్ చేసి మీ ప్రొఫైల్‌కు యాడ్ చేయండి." : "Upload an audio bio to add it to your profile."}</p>
      <label className="mx-auto block max-w-full text-xs text-slate-700">
        <span className="sr-only">{te ? "ఆడియో ఫైల్‌ను ఎంచుకోండి" : "Choose an audio file"}</span>
        <input type="file" accept="audio/*" onChange={handleVoiceUpload} className="max-w-full text-xs pt-2" />
      </label>
      {uploading && <div className="text-xs text-slate-500" role="status">{te ? "అప్‌లోడ్ అవుతోంది…" : "Uploading…"}</div>}
      {voicePrivate !== null && (
        <div className="mx-auto max-w-xs rounded-xl border border-slate-200 p-3 text-left">
          <div className="text-xs font-bold text-slate-700">{te ? "ఎవరు వినగలరు?" : "Who can hear it?"}</div>
          <p className="mt-1 text-[11px] text-slate-500">{voicePrivate
            ? (te ? "PRIVATE (default): మీరు + staff మాత్రమే వినగలరు." : "PRIVATE (default): only you and authorized staff can hear it.")
            : (te ? "లాగిన్ అయిన సభ్యులు వినగలరు." : "Signed-in members can hear it.")}</p>
          {/* One media decision, not one per file type: the voice note follows the photo
              setting, and the member is told that here, beside the toggle, rather than
              discovering it when a match she did not choose hears her. */}
          <p className="mt-1 text-[11px] text-slate-500">{te
            ? "మీ వాయిస్ పరిచయం మీ ఫోటో ఎంపికను అనుసరిస్తుంది: మీ ఫోటోను ఎంచుకున్న వారికి మాత్రమే పరిమితం చేస్తే, వారు మాత్రమే దీన్ని వినగలరు."
            : "Your voice note follows your photo setting: if you keep your photo to chosen people, only they can hear it."}</p>
          <button type="button" onClick={toggleVoicePrivacy} disabled={toggling}
            className="mt-2 w-full rounded-lg bg-[#7A0C2E] px-3 py-2 text-xs font-bold text-white disabled:opacity-50">
            {toggling ? (te ? "మారుతోంది…" : "Updating…") : voicePrivate
              ? (te ? "Matches కి అనుమతి ఇవ్వండి" : "Let matches hear it")
              : (te ? "PRIVATE చేయండి" : "Make private")}
          </button>
        </div>
      )}
      <Msg m={msg} />
    </section>
  );
}

/* ----------------  JATHAKAM ---------------- */
function JathakamPanel({ myId }: { myId: string }) {
  const { lang } = useLang();
  const te = lang === "te";
  const [uploading, setUploading] = useState(false);
  const [status, setStatus] = useState<Row | null>(null);
  const [msg, setMsgState] = useState<{ ok: boolean; text: string } | null>(null);
  // Same rule as the other /me panels: the note is composed in the language active when the
  // upload finishes, and the header toggle swaps the document in place. Drop the note on a
  // toggle, and drop a late note from an upload that started before it.
  const liveLang = useRef(lang);
  useEffect(() => { liveLang.current = lang; }, [lang]);
  const setMsg = useCallback((m: { ok: boolean; text: string } | null) => { if (m && lang !== liveLang.current) return; setMsgState(m); }, [lang]);
  useEffect(() => { setMsg(null); }, [lang, setMsg]);

  const [read, setRead] = useState<"loading" | "ready" | "error">("loading");
  const epoch = useRef(0);
  const loadStatus = useCallback(async () => {
    const current = ++epoch.current; setRead("loading");
    if (!myId) return;
    const result = await apiGet<Row>(`/api/astro/jathakam/${encodeURIComponent(myId)}`);
    if (current !== epoch.current) return;
    const data = result.data;
    if (!result.ok || !data || data.success !== true || data.tsap_id !== myId || !["unavailable", "pending_review", "review_recorded", "rejected"].includes(data.state) || data.calculation_available !== false || !Array.isArray(data.records) || (data.state === "unavailable" ? data.records.length !== 0 : data.records.length === 0)) { setStatus(null); setRead("error"); return; }
    setStatus(data); setRead("ready");
  }, [myId]);

  useEffect(() => { void loadStatus(); return () => { epoch.current++; }; }, [loadStatus]);

  const handleJathakamUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (read !== "ready") return;
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 8 * 1024 * 1024) {
      setMsg({ ok: false, text: te ? "ఫైల్ 8 MB లోపు ఉండాలి." : "The file must be 8 MB or smaller." });
      return;
    }
    setUploading(true);
    try { document.documentElement.dataset.langBusy = "1"; } catch { /* ignore */ }
    const fd = new FormData();
    fd.append("tsap_id", myId);
    fd.append("file", file);
    try {
      const res = await fetch("/api/astro/jathakam/upload", {
        method: "POST",
        headers: authHeaders(false, false),
        credentials: "same-origin",
        body: fd,
      });
      const d = await readApiJson(res);
      if (res.ok && d.success) {
        setMsg({ ok: true, text: te ? d.message_telugu || "జాతక పత్రం రివ్యూ queue లోకి వెళ్లింది." : d.message_en || "The horoscope document is pending review." });
        await loadStatus();
      } else {
        setMsg({ ok: false, text: apiDisplayMessage(d, te, te ? "అప్‌లోడ్ ఫెయిల్ అయింది. మళ్లీ ప్రయత్నించండి." : "Upload failed. Please try again.") });
      }
    } catch {
      setMsg({ ok: false, text: te ? "నెట్‌వర్క్ సమస్య. మళ్లీ ప్రయత్నించండి." : "A network error occurred. Please try again." });
    }
    setUploading(false);
    try { delete document.documentElement.dataset.langBusy; } catch { /* ignore */ }
  };

  const state = status?.state || "unavailable";
  const stateText = state === "pending_review"
    ? (te ? "రివ్యూ పెండింగ్" : "Pending review")
    : state === "review_recorded"
      ? (te ? "రివ్యూ నమోదు అయింది" : "Review recorded")
      : state === "rejected"
        ? (te ? "డిక్లైన్ అయింది" : "Rejected")
        : (te ? "డాక్యుమెంట్ సమర్పించలేదు" : "No document submitted");
  const explanation = state === "pending_review"
    ? (te ? "డాక్యుమెంట్ అందింది. Verify అయ్యే వరకు chart, score లేదా dosha ఫలితాన్ని చూపించం." : "The document was received. No chart, score, or dosha result is shown while it is unverified.")
    : state === "review_recorded"
      ? (te ? "రివ్యూ స్టేటస్ మాత్రమే నమోదు అయింది; ఇది authenticity certificate కాదు, పూర్తి chart ను automatic గా తయారు చేయదు." : "Only a review status is recorded; it is not an authenticity certificate and does not generate a complete chart automatically.")
      : state === "rejected"
        ? (te ? "ఏ జ్యోతిష్య ఫలితమూ తయారు చేయలేదు. అవసరం ఉంటే అనుమతి‌తో స్పష్టమైన డాక్యుమెంట్‌ను మళ్లీ పంపండి." : "No astrology result was generated. Re-upload a clearer document only when authorised.")
        : (te ? "నిజమైన PDF లేదా ఫోటోను అప్‌లోడ్ చేసిన తర్వాతే రివ్యూ ప్రారంభమవుతుంది." : "Review starts only after you upload a real PDF or photo.");

  return (
    <section className="mv-surface mv-surface__body text-center space-y-3">
      <div className="text-4xl" aria-hidden="true"><Orbit aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></div>
      <h2 className="text-base font-extrabold text-[#7A0C2E]">{te ? "నిజమైన జాతక డాక్యుమెంట్ రివ్యూ" : "Real Jathakam document review"}</h2>
      <p className="text-xs leading-relaxed text-slate-600">{te ? "Star-only లెక్కలు లేదా ఊహించిన chart చూపించం. మీ స్వంత జాతక డాక్యుమెంట్‌ను అప్‌లోడ్ చేసి రివ్యూ స్టేటస్‌ను మాత్రమే చూడండి." : "We do not show star-only calculations or an invented chart. Upload your own horoscope document and see only its review state."}</p>
      {read !== "ready" ? <div className="space-y-2"><p role={read === "error" ? "alert" : "status"} className="text-sm text-slate-600">{read === "error" ? (te ? "జాతక డాక్యుమెంట్ స్టేటస్ లోడ్ అవ్వలేదు. ఇది డాక్యుమెంట్ లేనట్లు కాదు." : "Horoscope document status could not be loaded. This does not mean no document was submitted.") : (te ? "జాతక డాక్యుమెంట్ స్టేటస్ లోడ్ అవుతోంది…" : "Loading horoscope document status…")}</p>{read === "error" && <button type="button" className="min-h-11 rounded-xl border border-maroon px-4 py-2 font-bold text-maroon" onClick={() => void loadStatus()}>{te ? "డాక్యుమెంట్ స్టేటస్ మళ్లీ లోడ్ చేయండి" : "Retry document status"}</button>}</div> : <div className="mv-note text-left">
        <div className="text-[10px] font-extrabold uppercase tracking-wide text-amber-800">{te ? "ఆధార స్టేటస్" : "Evidence status"}</div>
        <div className="mt-1 text-sm font-extrabold text-slate-900">{stateText}</div>
        <p className="mt-1 text-xs leading-relaxed text-slate-700">{explanation}</p>
      </div>}
      <div className="pt-2">
        <label className="mb-1 block text-xs font-bold text-slate-700">{te ? "జాతక PDF / ఫోటో అప్‌లోడ్" : "Upload horoscope PDF / photo"}:</label>
        <input type="file" disabled={read !== "ready" || uploading} aria-label={te ? "జాతకం ఫైల్ ఎంచుకోండి" : "Choose horoscope file"} accept="image/jpeg,image/png,image/webp,application/pdf" onChange={handleJathakamUpload} className="mx-auto block max-w-full text-xs" />
        {uploading && <div className="mt-1 text-xs text-slate-500" role="status">{te ? "అప్‌లోడ్ అవుతోంది…" : "Uploading…"}</div>}
        <Msg m={msg} />
      </div>
      <Link href="/porutham" className="inline-flex min-h-11 items-center justify-center rounded-2xl maroon-gradient px-5 py-2.5 text-xs font-bold text-white shadow-md">
        {te ? "పూర్తి జాతక రివ్యూ తెరవండి" : "Open full Jathakam review"} →
      </Link>
    </section>
  );
}

/* ----------------  SHARE ---------------- */
function SharePanel() {
  const { lang } = useLang();
  const te = lang === "te";

  return (
    <section className="mv-surface mv-surface__body space-y-3 text-center">
      <div className="text-4xl"><Share2 aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></div>
      <h2 className="text-base font-extrabold text-[#7A0C2E]">{te ? "ప్రొఫైల్ షేరింగ్ & బయోడేటా" : "Profile sharing and biodata"}</h2>
      <div className="flex flex-wrap justify-center gap-3">
        <Link href={`/biodata`} className="px-5 py-2.5 rounded-2xl gold-gradient text-maroon font-bold text-xs shadow-md">
          {te ? "HD బయోడేటా JPG డౌన్‌లోడ్" : "Download high-resolution biodata JPG"}
        </Link>
        <Link href="/referral" className="px-5 py-2.5 rounded-2xl maroon-gradient text-white font-bold text-xs shadow-md">
          {te ? "రెఫరల్ QR కోడ్" : "Referral QR code"}
        </Link>
      </div>
    </section>
  );
}

/* ----------------  ALERTS ---------------- */
function AlertsPanel() {
  const { lang } = useLang();
  const te = lang === "te";
  return (
    <section className="mv-surface mv-surface__body space-y-3 text-center">
      <div className="text-4xl" aria-hidden="true"><Bell aria-hidden="true" className="inline-block h-[1em] w-[1em] shrink-0 align-middle" /></div>
      <h2 className="text-base font-extrabold text-[#7A0C2E]">{te ? "మ్యాచ్ అలర్ట్స్" : "Match alerts"}</h2>
      <p className="mx-auto max-w-lg text-xs leading-relaxed text-slate-600">
        {te ? "ఈ ఖాతా‌లో మ్యాచ్ అలర్ట్‌లను ఇంకా సెటప్ చేయలేదు. కొత్త ప్రొఫైల్‌లను మ్యాచెస్ పేజీలో చూడండి." : "Match alerts are not configured for this account yet. Browse available profiles on the Matches page."}
      </p>
      <Link href="/matches" className="inline-flex min-h-11 items-center justify-center rounded-2xl bg-[#7A0C2E] px-5 py-2.5 text-xs font-bold text-white shadow-sm hover:brightness-110 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-[#7A0C2E]">
        {te ? "మ్యాచెస్ చూడండి" : "Browse matches"}
      </Link>
    </section>
  );
}
