"use client";

/**
 * ❤️ Shortlist workspace
 * ----------------------
 * One place to review saved profiles and keep a private reminder on each.
 *
 * Privacy rules enforced by the API and mirrored here:
 * • The list and the notes are owner-only; a missing/expired token shows a
 *   login gate instead of data.
 * • Notes never reach the other member — they are stored on the owner's
 *   shortlist row and returned only to that account.
 * • Nothing is written to localStorage except the session id the app already
 *   keeps; note drafts live in component state only until they are saved.
 */

import SceneStage from "@/components/SceneStage";
import { memberScene } from "@/lib/wedding-scenes";
import Link from "@/components/LocaleLink";
import { Heart, Radio, UserRound } from "lucide-react";
import "./discovery-workspace.css";
import { useCallback, useEffect, useRef, useState } from "react";
import { apiPost, authHeaders, readApiJson } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { useMemberId } from "@/lib/member-id";
import AuthGate from "@/components/AuthGate";
import { CardSkeletonList } from "@/components/Skeletons";
import ListStatusAnnouncer from "@/components/ListStatusAnnouncer";
import { Button, Card, CardBody, EmptyState, Field } from "@/components/ui";

type SavedProfile = {
  tsap_id?: string;
  full_name?: string;
  age?: number | string | null;
  caste?: string;
  district?: string;
  education?: string;
  job?: string;
  photo_url?: string;
  gender?: string;
};

type SavedItem = {
  saved_at?: string;
  note?: string;
  note_at?: string;
  profile?: SavedProfile;
};

const NOTE_MAX = 280;
const savedObject = (v: unknown): v is Record<string, any> => !!v && typeof v === "object" && !Array.isArray(v);
function validSavedList(data: unknown, owner: string): data is { tsap_id: string; saved: SavedItem[]; count: number } {
  if (!savedObject(data) || data.success === false || data.tsap_id !== owner || !Array.isArray(data.saved) ||
      typeof data.count !== "number" || !Number.isSafeInteger(data.count) || data.count !== data.saved.length) return false;
  const ids = new Set<string>();
  return data.saved.every((item: unknown) => {
    if (!savedObject(item) || !savedObject(item.profile)) return false;
    const p = item.profile;
    if (typeof p.tsap_id !== "string" || !/^[A-Za-z0-9_-]+$/.test(p.tsap_id) || p.tsap_id === owner || ids.has(p.tsap_id)) return false;
    ids.add(p.tsap_id);
    for (const k of ["full_name", "caste", "district", "education", "job", "photo_url", "gender"])
      if (p[k] != null && typeof p[k] !== "string") return false;
    if (p.age != null && typeof p.age !== "string" && !(typeof p.age === "number" && Number.isFinite(p.age))) return false;
    for (const k of ["saved_at", "note", "note_at"]) if (item[k] != null && typeof item[k] !== "string") return false;
    return true;
  });
}

function formatDate(value: string, te: boolean): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  try {
    return date.toLocaleDateString(te ? "te-IN" : "en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return value.slice(0, 10);
  }
}

export default function ShortlistWorkspace({ faith = "" }: { faith?: string }) {
  const { lang } = useLang();
  const te = lang === "te";

  const { id: myId } = useMemberId();
  const [items, setItems] = useState<SavedItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [unauthorized, setUnauthorized] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const loadEpoch = useRef(0);

  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [savingId, setSavingId] = useState("");
  const [removingId, setRemovingId] = useState("");
  const [notice, setNotice] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  const load = useCallback(async () => {
    if (!myId) {
      setLoading(false);
      return;
    }
    const epoch = ++loadEpoch.current;
    setLoading(true);
    setItems([]);
    setLoadError(false);
    setUnauthorized(false);
    try {
      const response = await fetch(`/api/saved/${encodeURIComponent(myId)}`, { headers: authHeaders() });
      if (epoch !== loadEpoch.current) return;
      if (response.status === 401 || response.status === 403) {
        setUnauthorized(true);
        setItems([]);
        return;
      }
      if (!response.ok) {
        setLoadError(true);
        return;
      }
      const data = await readApiJson(response);
      if (epoch !== loadEpoch.current) return;
      if (!validSavedList(data, myId)) throw new Error("Shortlist unavailable");
      const saved = data.saved;
      setItems(saved);
      const nextDrafts: Record<string, string> = {};
      for (const item of saved) {
        const id = String(item?.profile?.tsap_id || "");
        if (id) nextDrafts[id] = String(item?.note || "");
      }
      setDrafts(nextDrafts);
    } catch {
      if (epoch === loadEpoch.current) setLoadError(true);
    } finally {
      if (epoch === loadEpoch.current) setLoading(false);
    }
  }, [myId]);

  useEffect(() => {
    void load();
    return () => { loadEpoch.current++; };
  }, [load, attempt]);

  // `explicit` lets the clear action save "" without racing the draft state.
  const saveNote = async (profileId: string, explicit?: string) => {
    const note = String(explicit ?? drafts[profileId] ?? "").slice(0, NOTE_MAX);
    setSavingId(profileId);
    setNotice(null);
    const { ok, data } = await apiPost<{ success?: boolean; saved_id?: string; note?: string; note_at?: string }>(
      `/api/saved/${encodeURIComponent(myId)}/${encodeURIComponent(profileId)}/note`,
      { note },
    );
    setSavingId("");
    if (!ok || data?.success !== true || data.saved_id !== profileId || typeof data.note !== "string" || typeof data.note_at !== "string") {
      setNotice({ tone: "error", text: te ? "నోట్ సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "The note could not be saved. Please try again." });
      return;
    }
    setItems((previous) =>
      previous.map((item) =>
        String(item.profile?.tsap_id) === profileId
          ? { ...item, note: data.note, note_at: data.note_at }
          : item,
      ),
    );
    setDrafts((previous) => previous[profileId] === note ? { ...previous, [profileId]: data.note! } : previous);
    setNotice({ tone: "ok", text: te ? "నోట్ సేవ్ అయింది. ఇది మీకు మాత్రమే కనిపిస్తుంది." : "Note saved — only you can see it." });
  };

  const remove = async (profileId: string) => {
    setRemovingId(profileId);
    setNotice(null);
    const { ok, status, data } = await apiPost<{ success?: boolean; saved?: boolean }>("/api/save", { tsap_id: myId, saved_id: profileId, saved: false });
    setRemovingId("");
    if (status === 0) {
      setNotice({ tone: "error", text: te ? "తొలగించబడిందో కన్ఫర్మ్ చేయలేకపోయాం. మళ్లీ ప్రయత్నించడం సురక్షితం." : "Could not confirm removal. Retrying is safe." });
      return;
    }
    if (!ok || data?.success !== true || data.saved !== false) {
      setNotice({ tone: "error", text: te ? "తీసివేయడం కుదరలేదు. మళ్లీ ప్రయత్నించండి." : "Could not remove it. Please try again." });
      return;
    }
    setItems((previous) => previous.filter((item) => String(item.profile?.tsap_id) !== profileId));
  };

  if (unauthorized || (!loading && !myId)) {
    return <section className="mv-discovery-workspace mx-auto w-full max-w-4xl px-4 py-6 sm:px-6 sm:py-8"><header className="mv-discovery-heading"><h1>{te ? "మీ షార్ట్‌లిస్ట్" : "Your shortlist"}</h1></header><AuthGate note={te ? "మీరు దాచుకున్న ప్రొఫైళ్లు, నోట్స్ చూడటానికి లాగిన్ చేయండి." : "Log in to see your shortlist and notes."} /></section>;
  }

  return (
    <section className="mv-discovery-workspace mx-auto w-full max-w-4xl px-4 py-6 sm:px-6 sm:py-8" aria-label={te ? "మీ షార్ట్‌లిస్ట్" : "Your shortlist"}>
      <SceneStage
        /* The member's own community's frame when the server knew it, else this page's neutral
           still. */
        scene={memberScene(faith, "detail-shortlist")}
        step="03"
        eyebrow={te ? "మన వివాహ · షార్ట్‌లిస్ట్" : "MANA VIVAHA · SHORTLIST"}
        title={te ? "మీ షార్ట్‌లిస్ట్" : "Your shortlist"}
        lead={te ? "మీరు దాచుకున్న ప్రొఫైళ్లు, మీకు మాత్రమే కనిపించే నోట్స్." : "Profiles you saved, with private notes only you can see."}
      />
      <div className="mb-4 flex justify-end sm:mb-6">
        <Link
          href="/matches"
          className="inline-flex min-h-11 shrink-0 items-center justify-center rounded-full border border-maroon/30 px-4 py-2 text-xs font-bold text-maroon"
        >
          {te ? "ఇంకా వెతకండి →" : "Keep browsing →"}
        </Link>
      </div>

      {/* One region for the whole read: it is here before the request starts and
          still here when it ends, so it can say "loading" and then say what
          arrived. The skeleton stays silent (announce={false}) so the loading
          state is not announced twice. */}
      <ListStatusAnnouncer
        state={unauthorized ? "idle" : loadError ? "error" : loading ? "loading" : "ready"}
        loading={te ? "మీ షార్ట్‌లిస్ట్ లోడ్ అవుతోంది." : "Loading your shortlist."}
        loaded={
          items.length === 0
            ? te ? "షార్ట్‌లిస్ట్ లోడ్ అయింది. ఇది ఖాళీగా ఉంది." : "Shortlist loaded. It is empty."
            : te ? `షార్ట్‌లిస్ట్ లోడ్ అయింది. ${items.length} ప్రొఫైళ్లు ఉన్నాయి.` : `Shortlist loaded. ${items.length} saved profile${items.length === 1 ? "" : "s"}.`
        }
      />

      {notice && (
        <p
          role="status"
          className={`mb-4 rounded-2xl border px-3.5 py-2.5 text-xs font-semibold ${
            notice.tone === "ok"
              ? "border-emerald-300 bg-emerald-50 text-emerald-800"
              : "border-rose-300 bg-rose-50 text-rose-800"
          }`}
        >
          {notice.text}
        </p>
      )}

      {loading ? (
        <CardSkeletonList n={3} announce={false} />
      ) : loadError ? (
        <EmptyState
          icon={<Radio aria-hidden="true" className="h-6 w-6" />}
          title={te ? "షార్ట్‌లిస్ట్ లోడ్ కాలేదు" : "We couldn't load your shortlist"}
          description={te ? "లిస్ట్ రాలేదు. దాచుకున్న ప్రొఫైళ్లు లేవని దీని అర్థం కాదు. మళ్లీ ప్రయత్నించండి." : "The list is unavailable. This does not mean there are no saved profiles. Please retry."}
          action={
            <Button variant="outline" onClick={() => setAttempt((value) => value + 1)}>
              {te ? "మళ్లీ ప్రయత్నించండి" : "Retry"}
            </Button>
          }
        />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Heart aria-hidden="true" className="h-6 w-6" />}
          title={te ? "షార్ట్‌లిస్ట్ ఖాళీగా ఉంది" : "Your shortlist is empty"}
          description={
            te
              ? "సంబంధాలు వెతికేటప్పుడు దాచుకోండి అనే గుర్తును నొక్కితే ప్రొఫైళ్లు ఇక్కడ కనిపిస్తాయి."
              : "Tap the heart while browsing to keep profiles here."
          }
          action={
            <Button href="/matches" variant="secondary">
              {te ? "సంబంధాలు చూడండి" : "Browse matches"}
            </Button>
          }
        />
      ) : (
        <ul className="space-y-3">
          {items.map((item) => {
            const profile = item.profile || {};
            const id = String(profile.tsap_id || "");
            const draft = drafts[id] || "";
            const isSaving = savingId === id;
            const isRemoving = removingId === id;
            const meta = [profile.age ? `${profile.age}${te ? " సం." : "y"}` : "", profile.caste, profile.district]
              .filter(Boolean)
              .join(" · ");
            return (
              <li key={id}>
                <Card tone="brand" interactive className="mv-card">
                  <CardBody>
                    <div className="flex flex-col gap-3 sm:flex-row">
                      <div className="flex items-start gap-3 sm:w-52 sm:shrink-0">
                        <div className="grid h-20 w-16 shrink-0 place-items-center overflow-hidden rounded-xl border border-gold/40 bg-gradient-to-br from-rose-100 to-amber-50 text-2xl">
                          {profile.photo_url ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img src={profile.photo_url} alt="" className="h-full w-full object-cover" loading="lazy" />
                          ) : (
                            <UserRound aria-hidden="true" className="h-7 w-7" />
                          )}
                        </div>
                        <div className="min-w-0">
                          <Link href={`/search/${encodeURIComponent(id)}`} className="break-words text-sm font-extrabold text-navy hover:text-maroon">
                            {profile.full_name || id}
                          </Link>
                          <p className="break-all font-mono text-[10px] text-slate-500">{id}</p>
                          {meta && <p className="mt-0.5 break-words text-[11px] font-semibold text-slate-600">{meta}</p>}
                          {item.saved_at && formatDate(item.saved_at, te) && (
                            <p data-testid="saved-date" className="mt-0.5 text-[10px] text-slate-500">
                              {te ? "దాచుకున్న తేదీ" : "Saved"}: {formatDate(item.saved_at, te)}
                            </p>
                          )}
                        </div>
                      </div>

                      <div className="min-w-0 flex-1">
                        <Field
                          id={`note-${id}`}
                          label={te ? "నా ప్రైవేట్ నోట్" : "My private note"}
                          hint={
                            te
                              ? "ఇది మీకు మాత్రమే — ఆ ప్రొఫైల్ యజమానికి పంపబడదు."
                              : "Only you see this — it is never sent to the profile owner."
                          }
                        >
                          {({ controlId, describedBy }) => (
                            <textarea
                              id={controlId}
                              className="ds-control"
                              maxLength={NOTE_MAX}
                              value={draft}
                              aria-describedby={describedBy}
                              placeholder={te ? "ఉదా: ఆదివారం సాయంత్రం మాట్లాడాలి" : "e.g. call back after 6pm on Sunday"}
                              onChange={(event) =>
                                setDrafts((previous) => ({ ...previous, [id]: event.target.value }))
                              }
                            />
                          )}
                        </Field>
                        <div className="mt-2 flex flex-wrap items-center gap-2">
                          <Button
                            variant="secondary"
                            loading={isSaving}
                            disabled={isRemoving}
                            onClick={() => void saveNote(id)}
                          >
                            {te ? "నోట్ సేవ్" : "Save note"}
                          </Button>
                          {draft !== "" && (
                            <Button
                              variant="ghost"
                              disabled={isSaving || isRemoving}
                              onClick={() => {
                                setDrafts((previous) => ({ ...previous, [id]: "" }));
                                void saveNote(id, "");
                              }}
                            >
                              {te ? "నోట్ తొలగించు" : "Clear note"}
                            </Button>
                          )}
                          {draft !== (item.note || "") && <span className="text-[10px] font-semibold text-amber-800">{te ? "మార్పులు ఇంకా సేవ్ కాలేదు" : "Unsaved changes"}</span>}
                          <span className="ml-auto text-[10px] text-slate-500">
                            {draft.length}/{NOTE_MAX}
                          </span>
                        </div>
                      </div>

                      <div className="flex shrink-0 flex-wrap gap-2 sm:w-32 sm:flex-col">
                        <Button href={`/search/${encodeURIComponent(id)}`} variant="outline" block>
                          {te ? "ప్రొఫైల్" : "Profile"}
                        </Button>
                        <Button
                          variant="ghost"
                          block
                          loading={isRemoving}
                          disabled={isSaving}
                          onClick={() => void remove(id)}
                        >
                          {te ? "తీసివేయి" : "Remove"}
                        </Button>
                      </div>
                    </div>
                  </CardBody>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
