"use client";

// Three questions that decide whether a member can be matched at all.
//
// Twenty profiles carry an empty marital status, and marital status is not only a
// preference key on every saved preference set: it is a hard gate, so an empty one
// rejects every candidate. Those members cannot be matched by anyone and nothing on the
// site told them. Mother tongue and family type are ranking keys with the same gap.
//
// This rides the account page rather than interrupting: the member is already here, and
// the site is asking for facts a registration form never collected. It is not homework
// they are behind on.
//
// Only the fields actually missing are shown, and only from the three that gate or rank
// matching. Astrology fields are deliberately absent: a member who is guessing produces a
// value that is worse than an empty one, and those belong in the profile editor where
// someone who knows can fill them.

import { useEffect, useState } from "react";
import { apiGet, apiPost } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { useMemberId } from "@/lib/member-id";
import { FAMILY_TYPES, MARITAL_STATUS_FILTER_OPTIONS, MOTHER_TONGUES } from "@/lib/telugu-data";

type ProfileShape = {
  marital_status?: string;
  mother_tongue?: string;
  family_type?: string;
};

const ASK = [
  { key: "marital_status", en: "Marital status", te: "వైవాహిక స్థితి" },
  { key: "mother_tongue", en: "Mother tongue", te: "మాతృభాష" },
  { key: "family_type", en: "Family type", te: "కుటుంబ రకం" },
] as const;

export default function MatchFactsAsk() {
  const { id: myId } = useMemberId();
  const { te } = useLang();
  const [profile, setProfile] = useState<ProfileShape | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!myId) return;
    let active = true;
    void apiGet<{ profile?: ProfileShape }>(`/api/profile/${encodeURIComponent(myId)}`).then(({ ok, data }) => {
      if (!active || !ok) return;
      setProfile(data?.profile || {});
    });
    return () => { active = false; };
  }, [myId]);

  if (!profile) return null;
  const missing = ASK.filter((f) => !String(profile[f.key] || "").trim());
  if (!missing.length && !saved) return null;

  const save = async () => {
    if (!myId || saving) return;
    const body: Record<string, string> = { tsap_id: myId };
    for (const f of missing) if (values[f.key]) body[f.key] = values[f.key];
    if (Object.keys(body).length === 1) return;
    setSaving(true);
    setError("");
    try {
      const { ok, data } = await apiPost<{ success?: boolean }>("/api/profile/update", body);
      if (!ok || !data?.success) {
        setError(te ? "సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "That could not be saved. Please try again.");
        return;
      }
      setSaved(true);
      setProfile({ ...profile, ...body });
    } finally {
      setSaving(false);
    }
  };

  const optionsFor = (key: string) => {
    if (key === "marital_status") return MARITAL_STATUS_FILTER_OPTIONS.map((o) => ({ value: o.value, label: te ? o.te : o.en }));
    if (key === "mother_tongue") return MOTHER_TONGUES.map((v) => ({ value: v, label: v }));
    return FAMILY_TYPES.map((v) => ({ value: v, label: te ? (v === "Nuclear" ? "అణు కుటుంబం" : "సంయుక్త కుటుంబం") : v }));
  };

  return (
    <div role="status" className="mb-4 rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-sm font-black text-maroon">
        {te ? "మీ ప్రొఫైల్‌కు ఇంకా మూడు వివరాలు నింపాలి" : "Three details your profile is still missing"}
      </p>
      <p className="mt-1 text-xs text-slate-600">
        {te
          ? "ఇవి లేకపోతే సరిపోలికలు చూపించడం కష్టం. మీ రిజిస్ట్రేషన్ ఫారమ్ ఇవి అడగలేదు, ఇందులో మీ తప్పు లేదు."
          : "Without them we cannot show you the right matches. Your registration form never asked for them, so nothing here is your fault."}
      </p>

      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        {missing.map((f) => (
          <label key={f.key} className="block text-xs font-bold text-slate-800">
            {te ? f.te : f.en}
            <select
              className="mt-1 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium"
              value={values[f.key] || ""}
              onChange={(e) => setValues((prev) => ({ ...prev, [f.key]: e.target.value }))}
            >
              <option value="">{te ? "ఎంచుకోండి" : "Select"}</option>
              {optionsFor(f.key).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </label>
        ))}
      </div>

      <button type="button" onClick={() => void save()} disabled={saving}
        className="mv-btn mt-3 inline-flex min-h-11 items-center px-4 text-xs font-black">
        {te ? "సేవ్ చేయండి" : "Save these"}
      </button>

      {saved && <p className="mt-2 text-xs font-bold text-emerald-800">{te ? "సేవ్ అయింది." : "Saved."}</p>}
      {error && <p role="alert" className="mt-2 text-xs font-bold text-rose-700">{error}</p>}
    </div>
  );
}
