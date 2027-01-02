"use client";
/**
 * WHO CAN SEE YOUR BIRTH DETAILS AND YOUR PHOTO — the member's own screen.
 *
 * Gap P1-9. Every decision here is made by the server: this page asks
 * /api/profile/{id}/grants what the store currently says and shows that answer. It
 * never hides or reveals a field on its own authority, and it never claims a member
 * can see something the server would withhold.
 *
 * Three things the page has to make obvious in one glance:
 *   • what is shared by default (star, rasi, gothram) and what is never shared
 *     (exact date of birth, birth time, birth place, dosham) until a grant exists;
 *   • how to switch a field to per-viewer and how to grant one named person;
 *   • how to take it back, with the same weight as granting it.
 */
import { useCallback, useEffect, useState } from "react";
import { apiDisplayMessage, authHeaders } from "@/lib/api";
import { useSession } from "@/lib/auth";
import { useLang } from "@/lib/lang";

type Field = "birth_details" | "photo";
type Mode = "public" | "per_viewer";
type Grant = {
  id?: string;
  viewer_id?: string;
  field?: Field;
  created_at?: string;
  expires_at?: string;
  revoked_at?: string;
  active?: boolean;
};
type LogRow = { id?: string; at?: string; event?: string; viewer_id?: string; field?: string; surface?: string };

const COPY = {
  en: {
    title: "Who can see your birth details and your photo",
    intro:
      "You decide this one person at a time. Nothing here changes what other members already see until you save it.",
    defaultHeading: "What is shared by default",
    defaultBody:
      "Approved members can see your star, rasi and gothram. Your exact date of birth, birth time, birth place and dosham are never shown to anyone unless you grant that person.",
    photoDefault:
      "Your photo follows the setting you already chose: public, or private until you approve a request.",
    mediaPromise:
      "Your photo and your voice note are visible to members who are signed in, not to the public web.",
    photoStillFound:
      "If you keep your photo to chosen people, your profile still appears in lists with a card that shows your details instead of your photo. Tightening your photo does not remove you from the site.",
    neverHeading: "Never shared with anyone",
    neverBody: "Your phone number, email and password are not part of this screen and are never shown on a profile.",
    fieldsHeading: "Your two choices",
    birthField: "Birth details",
    photoField: "Photo",
    modePublic: "Everyone can see",
    modePerViewer: "Only people I choose",
    grantHeading: "Let one person see it",
    grantMemberId: "Member ID (TSAP)",
    grantField: "What to share",
    grantDays: "For how many days (30 if you leave it blank)",
    grantEndsOn: "Access ends on",
    grantDaysRange: "Enter between 1 and 365 days, or leave it blank for 30 days.",
    grantSubmit: "Grant access",
    grantsHeading: "Who you have let in",
    grantsEmpty: "You have not granted anyone yet.",
    activeLabel: "Active",
    revokedLabel: "Withdrawn",
    expiredLabel: "Expired",
    revoke: "Take it back",
    revoking: "Taking it back…",
    logHeading: "Recent activity",
    logEmpty: "No activity recorded yet.",
    eventGrant: "You granted access",
    eventRevoke: "You took access back",
    eventViewAllowed: "They opened it",
    eventViewDenied: "Someone asked without access",
    viewAstroAllowed: "They opened your star and rasi",
    viewAstroDenied: "Someone asked for your star and rasi without access",
    viewBirthAllowed: "They opened your birth details",
    viewBirthDenied: "Someone asked for your birth details without access",
    viewPhotoAllowed: "They opened your photo",
    viewPhotoLinkAllowed: "They opened your photo through a link you shared",
    viewPhotoPublicAllowed: "They opened your photo, which every signed-in member can see",
    viewVoiceAllowed: "They listened to your voice note",
    viewVoiceDenied: "Someone asked to hear your voice note without access",
    voiceFollowsMedia: "Your voice note follows the same choice: if you keep your photo to chosen people, only they can hear it.",
    viewPhotoDenied: "Someone asked for your photo without access",
    eventSettingPublic: "You set a field to everyone",
    eventSettingPerViewer: "You set a field to chosen people",
    eventRecovered: "Privacy settings recovered",
    loading: "Reading your settings…",
    loadFailed: "We could not read your privacy settings.",
    retry: "Try again",
    saveFailed: "That was not saved. Please try again.",
    savedMode: "Saved.",
    granted: "Access granted.",
    revoked: "Access taken back.",
    signIn: "Sign in to see and change who can see your details.",
    invalidId: "Enter the member ID exactly as it appears on their profile.",
    unknownViewer: "No member with that ID.",
    blockedViewer: "You have blocked this member, so access cannot be granted.",
    auditGap: "The activity log is running behind. Recent entries may be missing.",
    storeBroken: "We could not read all of your privacy settings safely. The two choices below are the ones in force now; anything you have not chosen yourself stays off until this is fixed.",
    storeDefault: "You have not changed these yet, so both are set to everyone. That is the default, not a choice you made.",
  },
  te: {
    title: "మీ జనన వివరాలు, ఫోటో ఎవరు చూడగలరు",
    intro:
      "ఒక్కొక్కరికి మీరే నిర్ణయిస్తారు. మీరు సేవ్ చేసే వరకు ఇక్కడ ఏదీ మారదు.",
    defaultHeading: "మీరు ఏమీ ఎంచుకోకముందే ఏమి కనిపిస్తుంది",
    defaultBody:
      "ఆమోదించబడిన సభ్యులు మీ నక్షత్రం, రాశి, గోత్రం చూడగలరు. మీ పుట్టిన తేదీ, పుట్టిన సమయం, పుట్టిన స్థలం, దోషం మీరు అనుమతి ఇచ్చిన వ్యక్తికి తప్ప ఎవరికీ కనిపించవు.",
    photoDefault:
      "మీ ఫోటో మీరు ఇప్పటికే ఎంచుకున్న సెట్టింగ్‌ను అనుసరిస్తుంది: అందరికీ కనిపించేలా, లేదా మీరు అనుమతించే వరకు ప్రైవేట్‌గా.",
    mediaPromise:
      "మీ ఫోటో మరియు మీ వాయిస్ పరిచయం లాగిన్ అయిన సభ్యులకు మాత్రమే కనిపిస్తాయి, పబ్లిక్ వెబ్‌కు కాదు.",
    photoStillFound:
      "మీరు ఫోటోను ఎంచుకున్న వారికి మాత్రమే పరిమితం చేసినా, మీ ప్రొఫైల్ జాబితాల్లో ఫోటోకు బదులు మీ వివరాలతో కనిపిస్తుంది. ఫోటో పరిమితి మిమ్మల్ని సైట్ నుంచి తొలగించదు.",
    neverHeading: "ఎవరికీ చూపించనివి",
    neverBody: "మీ ఫోన్ నంబర్, ఈమెయిల్, పాస్‌వర్డ్ ఈ స్క్రీన్‌లో భాగం కావు; ప్రొఫైల్‌లో ఎప్పుడూ కనిపించవు.",
    fieldsHeading: "మీ రెండు ఎంపికలు",
    birthField: "జనన వివరాలు",
    photoField: "ఫోటో",
    modePublic: "అందరూ చూడగలరు",
    modePerViewer: "నేను ఎంచుకున్న వారు మాత్రమే",
    grantHeading: "ఒకరికి మాత్రమే అనుమతి ఇవ్వండి",
    grantMemberId: "సభ్యుల ID (TSAP)",
    grantField: "ఏమి పంచుకోవాలి",
    grantDays: "ఎన్ని రోజులకు (ఖాళీగా వదిలితే 30 రోజులు)",
    grantEndsOn: "అనుమతి ముగిసే తేదీ",
    grantDaysRange: "1 నుంచి 365 రోజుల మధ్య ఇవ్వండి, లేదా ఖాళీగా వదిలితే 30 రోజులు.",
    grantSubmit: "అనుమతి ఇవ్వండి",
    grantsHeading: "మీరు అనుమతి ఇచ్చిన వారు",
    grantsEmpty: "మీరు ఇంకా ఎవరికీ అనుమతి ఇవ్వలేదు.",
    activeLabel: "అమలులో ఉంది",
    revokedLabel: "తీసేయబడింది",
    expiredLabel: "గడువు ముగిసింది",
    revoke: "తిరిగి తీసేయండి",
    revoking: "తీసేస్తోంది…",
    logHeading: "ఇటీవలి యాక్టివిటీ",
    logEmpty: "ఇంకా ఏ యాక్టివిటీ నమోదు కాలేదు.",
    eventGrant: "మీరు అనుమతి ఇచ్చారు",
    eventRevoke: "మీరు అనుమతి తీసేశారు",
    eventViewAllowed: "వారు తెరిచారు",
    eventViewDenied: "అనుమతి లేకుండా ఎవరో చూడాలని ప్రయత్నించారు",
    viewAstroAllowed: "వారు మీ నక్షత్రం మరియు రాశి తెరిచారు",
    viewAstroDenied: "అనుమతి లేకుండా ఎవరో మీ నక్షత్రం మరియు రాశి అడిగారు",
    viewBirthAllowed: "వారు మీ జనన వివరాలు తెరిచారు",
    viewBirthDenied: "అనుమతి లేకుండా ఎవరో మీ జనన వివరాలు అడిగారు",
    viewPhotoAllowed: "వారు మీ ఫోటో తెరిచారు",
    viewPhotoLinkAllowed: "మీరు పంచుకున్న లింక్ ద్వారా వారు మీ ఫోటో తెరిచారు",
    viewPhotoPublicAllowed: "మీ ఫోటో లాగిన్ అయిన ప్రతి సభ్యుడికి కనిపిస్తుంది; వారు దాన్ని తెరిచారు",
    viewVoiceAllowed: "వారు మీ వాయిస్ పరిచయం విన్నారు",
    viewVoiceDenied: "అనుమతి లేకుండా ఎవరో మీ వాయిస్ పరిచయం వినాలని అడిగారు",
    voiceFollowsMedia: "మీ వాయిస్ పరిచయం కూడా ఇదే ఎంపికను అనుసరిస్తుంది: మీ ఫోటోను ఎంచుకున్న వారికి మాత్రమే పరిమితం చేస్తే, వారు మాత్రమే దాన్ని వినగలరు.",
    viewPhotoDenied: "అనుమతి లేకుండా ఎవరో మీ ఫోటో అడిగారు",
    eventSettingPublic: "ఒక ఫీల్డ్‌ను అందరికీ చేశారు",
    eventSettingPerViewer: "ఒక ఫీల్డ్‌ను ఎంచుకున్న వారికి చేశారు",
    eventRecovered: "గోప్యత సెట్టింగ్‌లు పునరుద్ధరించబడ్డాయి",
    loading: "మీ సెట్టింగ్‌లు చదువుతోంది…",
    loadFailed: "మీ గోప్యత సెట్టింగ్‌లు చదవలేకపోయాం.",
    retry: "మళ్లీ ప్రయత్నించండి",
    saveFailed: "అది సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి.",
    savedMode: "సేవ్ అయింది.",
    granted: "అనుమతి ఇచ్చారు.",
    revoked: "అనుమతి తీసేశారు.",
    signIn: "మీ వివరాలు ఎవరు చూడగలరో చూడాలంటే లాగిన్ చేయండి.",
    invalidId: "ప్రొఫైల్‌లో ఉన్నట్టుగానే సభ్యుల ID ఇవ్వండి.",
    unknownViewer: "ఆ ID తో సభ్యుడు లేరు.",
    blockedViewer: "మీరు ఈ సభ్యుడిని బ్లాక్ చేశారు, అనుమతి ఇవ్వలేము.",
    auditGap: "యాక్టివిటీ లాగ్ వెనుకబడి ఉంది. కొన్ని ఎంట్రీలు మిస్ అవ్వవచ్చు.",
    storeBroken: "మీ గోప్యతా సెట్టింగ్‌లను పూర్తిగా సురక్షితంగా చదవలేకపోయాం. ఇప్పుడు అమలులో ఉన్నది క్రింది రెండు ఎంపికలే; మీరు స్వయంగా ఎంచుకోనిది ఇది సరిచేసే వరకు ఆఫ్‌లో ఉంటుంది.",
    storeDefault: "మీరు ఇంకా ఏమీ మార్చలేదు, కాబట్టి రెండూ అందరికీ కనిపిస్తాయి. ఇది మీరు ఎంచుకున్నది కాదు, డిఫాల్ట్ సెట్టింగ్.",
  },
} as const;

export default function GrantsPageClient() {
  const { lang } = useLang();
  const te = lang === "te";
  const copy = COPY[te ? "te" : "en"];
  const { tsapId, authenticated, ready } = useSession();

  const [settings, setSettings] = useState<Record<Field, Mode> | null>(null);
  const [grants, setGrants] = useState<Grant[]>([]);
  const [log, setLog] = useState<LogRow[]>([]);
  // The log note and the revoke warning are written by the server in both languages,
  // so the screen keeps both and picks by the member's language. Reading only the
  // English one left the longest paragraph on the Telugu screen in English.
  const [logNoteEn, setLogNoteEn] = useState("");
  const [logNoteTe, setLogNoteTe] = useState("");
  const [warnEn, setWarnEn] = useState("");
  const [warnTe, setWarnTe] = useState("");
  const [audit, setAudit] = useState<{ audit_gaps?: number; store_status?: string }>({});
  // "absent" is not a failure. It is the store nobody has written to yet, and the backend
  // resolves both fields to public in that state (profile_grants.setting: an absent store is
  // "nobody has chosen anything yet", while only a quarantined or unreadable one fails
  // closed). The condition here used to treat every status except "ok" as broken, so a
  // member who had never opened this screen was told nothing was shared while both fields
  // were public - the one direction this screen must never be wrong in. A status we do not
  // recognise still warns, because an unknown store is not evidence that anything is safe.
  const storeFailClosed = Boolean(audit.store_status) && audit.store_status !== "ok"
    && audit.store_status !== "absent";
  const [loadFailed, setLoadFailed] = useState(false);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");

  const [viewerId, setViewerId] = useState("");
  const [grantField, setGrantField] = useState<Field>("birth_details");
  const [grantDays, setGrantDays] = useState("");
  // What the server will actually store, shown before she saves. A blank field is
  // not "forever" any more: it is the 30-day default, and the end date is put on
  // screen so the window is something she read rather than something she got.
  const grantDaysNumber = grantDays.trim() ? Number(grantDays.trim()) : 30;
  const grantDaysValid = !grantDays.trim() || (grantDaysNumber >= 1 && grantDaysNumber <= 365);
  const grantEndsOn = (() => {
    const when = new Date();
    when.setDate(when.getDate() + (grantDaysValid ? grantDaysNumber : 30));
    return when.toISOString().slice(0, 10);
  })();

  const load = useCallback(async () => {
    if (!authenticated || !tsapId) return;
    setLoadFailed(false);
    try {
      const res = await fetch(`/api/profile/${encodeURIComponent(tsapId)}/grants`, { headers: authHeaders() });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(apiDisplayMessage(data, te, "load failed"));
      setSettings({
        birth_details: (data.settings?.birth_details as Mode) || "public",
        photo: (data.settings?.photo as Mode) || "public",
      });
      setGrants(Array.isArray(data.grants) ? (data.grants as Grant[]) : []);
      setLog(Array.isArray(data.log) ? (data.log as LogRow[]) : []);
      setLogNoteEn(String(data.log_note_en || ""));
      setLogNoteTe(String(data.log_note_telugu || ""));
      setAudit(data.audit && typeof data.audit === "object" ? data.audit : {});
    } catch {
      setLoadFailed(true);
    }
  }, [authenticated, tsapId, te]);

  useEffect(() => {
    void load();
  }, [load]);

  async function setMode(field: Field, mode: Mode) {
    if (!tsapId || busy) return;
    setBusy("mode:" + field);
    setNote("");
    try {
      const res = await fetch(`/api/profile/${encodeURIComponent(tsapId)}/grants/settings`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ field, mode }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(apiDisplayMessage(data, te, "save failed"));
      setSettings({
        birth_details: (data.settings?.birth_details as Mode) || "public",
        photo: (data.settings?.photo as Mode) || "public",
      });
      setNote(copy.savedMode);
    } catch {
      setNote(copy.saveFailed);
    } finally {
      setBusy("");
    }
  }

  async function submitGrant(event: React.FormEvent) {
    event.preventDefault();
    if (!tsapId || busy) return;
    const clean = viewerId.trim().toUpperCase();
    if (!/^[A-Z0-9-]{3,32}$/.test(clean)) {
      setNote(copy.invalidId);
      return;
    }
    if (!grantDaysValid) {
      setNote(copy.grantDaysRange);
      return;
    }
    setBusy("grant");
    setNote("");
    try {
      const body: Record<string, unknown> = { viewer_id: clean, field: grantField };
      if (grantDays.trim()) body.days = Number(grantDays.trim());
      const res = await fetch(`/api/profile/${encodeURIComponent(tsapId)}/grants`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify(body),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        // A reason code, not the server's sentence: rewording the message must not
        // change which refusal the member sees, and the screen keeps its own copy.
        const detail = data.detail as { reason?: string } | string | undefined;
        const reason = detail && typeof detail === "object" ? String(detail.reason || "") : "";
        setNote(reason === "blocked_viewer" ? copy.blockedViewer
          : reason === "unknown_viewer" ? copy.unknownViewer : copy.saveFailed);
        return;
      }
      setViewerId("");
      setGrantDays("");
      setNote(copy.granted);
      await load();
    } catch {
      setNote(copy.saveFailed);
    } finally {
      setBusy("");
    }
  }

  async function revoke(grant: Grant) {
    if (!tsapId || busy) return;
    setBusy("revoke:" + (grant.viewer_id || ""));
    setNote("");
    setWarnEn("");
    setWarnTe("");
    try {
      const res = await fetch(`/api/profile/${encodeURIComponent(tsapId)}/grants/revoke`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ viewer_id: grant.viewer_id, field: grant.field }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(apiDisplayMessage(data, te, "revoke failed"));
      setNote(copy.revoked);
      setWarnEn(String(data.warning_en || ""));
      setWarnTe(String(data.warning_telugu || ""));
      await load();
    } catch {
      setNote(copy.saveFailed);
    } finally {
      setBusy("");
    }
  }

  if (!ready) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <p role="status" className="text-sm text-[color:var(--ds-ink)]">{copy.loading}</p>
      </div>
    );
  }

  if (!authenticated || !tsapId) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8">
        <h1 className="text-xl font-bold text-[color:var(--ds-maroon)]">{copy.title}</h1>
        <p className="mt-2 text-sm text-[color:var(--ds-ink)]">{copy.signIn}</p>
      </div>
    );
  }

  const fieldLabel = (field: Field) => (field === "birth_details" ? copy.birthField : copy.photoField);
  // A read row names what was disclosed, in the sentence rather than beside it: "They
  // opened it - birth details" was read as one statement about a date of birth even
  // when the payload carried only the star and the rasi.
  const viewLabel = (event: string, field?: string, surface?: string) => {
    const seen = event === "view_allowed";
    // A read through a signed link is the one photo read with no session behind it.
    // "They opened your photo" would read like the profile read it is not, so the
    // sentence says how it was reached.
    if (surface === "signed_link" && field === "photo" && seen) return copy.viewPhotoLinkAllowed;
    // A photo the member keeps public is opened by ordinary browsing, not by anyone she
    // approved. The sentence says so, so it cannot be mistaken for the link row above.
    if (surface === "photo_public" && field === "photo" && seen) return copy.viewPhotoPublicAllowed;
    if (field === "astro") return seen ? copy.viewAstroAllowed : copy.viewAstroDenied;
    if (field === "birth_details") return seen ? copy.viewBirthAllowed : copy.viewBirthDenied;
    if (field === "photo") return seen ? copy.viewPhotoAllowed : copy.viewPhotoDenied;
    if (field === "voice") return seen ? copy.viewVoiceAllowed : copy.viewVoiceDenied;
    return seen ? copy.eventViewAllowed : copy.eventViewDenied;
  };
  const eventLabel = (event?: string, field?: string, surface?: string) => {
    switch (event) {
      case "grant":
        return copy.eventGrant;
      case "revoke":
        return copy.eventRevoke;
      case "view_allowed":
      case "view_denied":
        return viewLabel(event, field, surface);
      case "setting_public":
        return copy.eventSettingPublic;
      case "setting_per_viewer":
        return copy.eventSettingPerViewer;
      case "recovered":
        return copy.eventRecovered;
      default:
        return event || "";
    }
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-8" data-testid="grants-page">
      <h1 className="text-xl font-bold text-[color:var(--ds-maroon)]">{copy.title}</h1>
      <p className="mt-2 text-sm text-[color:var(--ds-ink)]">{copy.intro}</p>

      <section aria-labelledby="grants-default-heading" className="mt-4 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
        <h2 id="grants-default-heading" className="text-sm font-bold text-[color:var(--ds-maroon)]">
          {copy.defaultHeading}
        </h2>
        <p className="mt-2 text-sm text-stone-700">{copy.defaultBody}</p>
        <p className="mt-1 text-sm text-stone-700">{copy.mediaPromise}</p>
        <p className="mt-1 text-sm text-stone-700">{copy.voiceFollowsMedia}</p>
        <p className="mt-1 text-sm text-stone-700">{copy.photoDefault}</p>
        <p className="mt-1 text-sm text-stone-700">{copy.photoStillFound}</p>
      </section>

      <section aria-labelledby="grants-never-heading" className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
        <h2 id="grants-never-heading" className="text-sm font-bold text-[color:var(--ds-maroon)]">
          {copy.neverHeading}
        </h2>
        <p className="mt-2 text-sm text-stone-700">{copy.neverBody}</p>
      </section>

      {loadFailed ? (
        <section className="mt-3 rounded-2xl border border-amber-300 bg-amber-50 p-4">
          <p className="text-sm text-amber-900">
            {copy.loadFailed}{" "}
            <button type="button" onClick={() => void load()} className="font-bold underline">
              {copy.retry}
            </button>
          </p>
        </section>
      ) : settings === null ? (
        <p role="status" className="mt-3 text-sm text-[color:var(--ds-ink)]">{copy.loading}</p>
      ) : (
        <>
          {typeof audit.audit_gaps === "number" && audit.audit_gaps > 0 ? (
            <p role="status" className="mt-3 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">{copy.auditGap}</p>
          ) : null}

          <section aria-labelledby="grants-fields-heading" className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
            <h2 id="grants-fields-heading" className="text-sm font-bold text-[color:var(--ds-maroon)]">
              {copy.fieldsHeading}
            </h2>
            {/* The state of the store is a statement about these two choices, so it sits
                where the choices begin. It used to render between the "never shared"
                box and this one, which put a sentence about visibility directly under a
                heading asserting that nothing is shared: on a phone those two read as one
                thought, and in the absent case the pair contradicted each other. */}
            {storeFailClosed ? (
              <p data-testid="store-warning" role="status" className="mt-2 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">{copy.storeBroken}</p>
            ) : audit.store_status === "absent"
              && settings.birth_details === "public" && settings.photo === "public" ? (
              <p data-testid="store-default" role="status" className="mt-2 rounded-xl bg-stone-50 p-3 text-sm text-stone-700">{copy.storeDefault}</p>
            ) : null}
            {(["birth_details", "photo"] as Field[]).map((field) => (
              <div key={field} className="mt-3 border-t border-stone-100 pt-3 first:border-0 first:pt-0">
                <p className="text-sm font-bold text-stone-800">{fieldLabel(field)}</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {(["public", "per_viewer"] as Mode[]).map((mode) => {
                    const selected = settings[field] === mode;
                    return (
                      <button
                        key={mode}
                        type="button"
                        aria-pressed={selected}
                        disabled={busy === "mode:" + field}
                        onClick={() => void setMode(field, mode)}
                        className={
                          selected
                            ? "rounded-full bg-[color:var(--ds-maroon)] px-3 py-2 text-xs font-bold text-white"
                            : "rounded-full border border-stone-300 px-3 py-2 text-xs font-bold text-stone-700"
                        }
                      >
                        {mode === "public" ? copy.modePublic : copy.modePerViewer}
                      </button>
                    );
                  })}
                </div>
                <p className="mt-1 text-[11px] text-[color:var(--ds-ink)]">
                  {settings[field] === "public" ? copy.modePublic : copy.modePerViewer}
                </p>
              </div>
            ))}
          </section>

          <section aria-labelledby="grants-grant-heading" className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
            <h2 id="grants-grant-heading" className="text-sm font-bold text-[color:var(--ds-maroon)]">
              {copy.grantHeading}
            </h2>
            <form onSubmit={submitGrant} className="mt-2 grid gap-2 sm:grid-cols-2">
              <label className="text-xs font-bold text-stone-700">
                {copy.grantMemberId}
                <input
                  value={viewerId}
                  onChange={(event) => setViewerId(event.target.value)}
                  className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2 text-sm"
                  autoComplete="off"
                />
              </label>
              <label className="text-xs font-bold text-stone-700">
                {copy.grantField}
                <select
                  value={grantField}
                  onChange={(event) => setGrantField(event.target.value as Field)}
                  className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2 text-sm"
                >
                  <option value="birth_details">{copy.birthField}</option>
                  <option value="photo">{copy.photoField}</option>
                </select>
              </label>
              <label className="text-xs font-bold text-stone-700">
                {copy.grantDays}
                <input
                  value={grantDays}
                  onChange={(event) => setGrantDays(event.target.value.replace(/[^0-9]/g, ""))}
                  inputMode="numeric"
                  className="mt-1 w-full rounded-lg border border-stone-300 px-3 py-2 text-sm"
                />
                <span
                  className="mt-1 block text-[11px] font-normal text-[color:var(--ds-ink)]"
                  data-testid="grant-end-date"
                >
                  {grantDaysValid ? `${copy.grantEndsOn} ${grantEndsOn}` : copy.grantDaysRange}
                </span>
              </label>
              <button
                type="submit"
                disabled={busy === "grant"}
                className="mt-5 h-11 rounded-xl bg-[color:var(--ds-maroon)] px-4 text-sm font-bold text-white"
              >
                {copy.grantSubmit}
              </button>
            </form>
            {note ? (
              <p role="status" className="mt-2 text-xs font-bold text-emerald-800">
                {note}
              </p>
            ) : null}
          </section>

          <section aria-labelledby="grants-list-heading" className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
            <h2 id="grants-list-heading" className="text-sm font-bold text-[color:var(--ds-maroon)]">
              {copy.grantsHeading}
            </h2>
            {grants.filter((row) => row.active).length === 0 ? (
              <p className="mt-2 text-sm text-[color:var(--ds-ink)]">{copy.grantsEmpty}</p>
            ) : (
              <ul className="mt-2 divide-y divide-stone-100">
                {grants
                  .filter((row) => row.active)
                  .map((row) => (
                    <li key={(row.id || "") + (row.viewer_id || "") + (row.field || "")} className="flex flex-wrap items-center justify-between gap-2 py-2">
                      <span className="text-sm text-stone-800">
                        <strong>{row.viewer_id}</strong> · {fieldLabel(row.field as Field)}
                        {row.expires_at ? <span className="text-[11px] text-[color:var(--ds-ink)]"> · {row.expires_at.slice(0, 10)}</span> : null}
                      </span>
                      <button
                        type="button"
                        onClick={() => void revoke(row)}
                        disabled={busy === "revoke:" + (row.viewer_id || "")}
                        className="h-9 rounded-lg border border-stone-300 px-3 text-xs font-bold text-stone-800"
                      >
                        {busy === "revoke:" + (row.viewer_id || "") ? copy.revoking : copy.revoke}
                      </button>
                    </li>
                  ))}
              </ul>
            )}
          </section>

          <section aria-labelledby="grants-log-heading" className="mt-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
            <h2 id="grants-log-heading" className="text-sm font-bold text-[color:var(--ds-maroon)]">
              {copy.logHeading}
            </h2>
            <p className="mt-1 text-[11px] text-[color:var(--ds-ink)]">{te ? logNoteTe : logNoteEn}</p>
            {(te ? warnTe : warnEn) ? (
              <p role="status" className="mt-2 rounded-lg bg-amber-50 px-2 py-1 text-[11px] font-bold text-amber-900">
                {te ? warnTe : warnEn}
              </p>
            ) : null}
            {log.length === 0 ? (
              <p className="mt-2 text-sm text-[color:var(--ds-ink)]">{copy.logEmpty}</p>
            ) : (
              <ul className="mt-2 space-y-1">
                {log.slice(0, 20).map((row) => (
                  <li key={row.id || (row.at || "") + (row.event || "")} className="text-xs text-stone-700">
                    {eventLabel(row.event, row.field, row.surface)}
                    {row.viewer_id ? <> · {row.viewer_id}</> : null}
                    {row.at ? <span className="text-[color:var(--ds-ink)]"> · {row.at.replace("T", " ").slice(0, 16)}</span> : null}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  );
}
