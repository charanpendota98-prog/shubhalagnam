"use client";

// The member's own answer about their gender.
//
// A registration form fault could store a gender the member never chose. When that
// happens the row is held: approval is refused until the member says which applies.
// Until this screen existed the hold was silent - the backend route
// /api/profile/gender-confirm worked and nothing called it - so the only way to get
// an answer was for staff to phone the member. A capability with no caller is not a
// feature.
//
// What the member sees here: what is stored, what is being asked, and that their
// answer is what gets recorded. Their answer is the authority, including when it says
// the stored value is right. This screen approves nothing, rejects nothing and
// unhides nothing; it only gives the member a way to answer.

import { useEffect, useState } from "react";
import Link from "@/components/LocaleLink";
import { apiGet, apiPost } from "@/lib/api";
import { useLang } from "@/lib/lang";
import { useMemberId } from "@/lib/member-id";

type ProfileShape = {
  gender?: string;
  full_name?: string;
  gender_review?: { state?: string; needs_answer?: boolean };
};

export default function GenderConfirmClient() {
  const { id: myId } = useMemberId();
  const { te } = useLang();
  const [profile, setProfile] = useState<ProfileShape | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!myId) return;
    let active = true;
    void apiGet<{ profile?: ProfileShape }>(`/api/profile/${encodeURIComponent(myId)}`).then(({ ok, data }) => {
      if (!active) return;
      if (ok && data?.profile) setProfile(data.profile);
      setLoading(false);
    });
    return () => { active = false; };
  }, [myId]);

  const stored = String(profile?.gender || "");
  const needsAnswer = Boolean(profile?.gender_review?.needs_answer);

  const answer = async (value: "Bride" | "Groom") => {
    if (!myId || saving) return;
    setSaving(true);
    setError("");
    try {
      const { ok, data } = await apiPost<{ success?: boolean; blocked?: string; message_en?: string }>(
        "/api/profile/gender-confirm",
        { tsap_id: myId, gender: value },
      );
      if (!ok || !data?.success) {
        setError(data?.message_en || (te ? "మీ సమాధానం సేవ్ కాలేదు. మళ్లీ ప్రయత్నించండి." : "Your answer could not be saved. Please try again."));
        return;
      }
      setDone(te
        ? "మీ సమాధానం రికార్డ్ అయింది."
        : "Your answer has been recorded.");
      setProfile((prev) => ({ ...(prev || {}), gender_review: { state: "member_confirmed", needs_answer: Boolean(data?.blocked) } }));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="mv-surface mv-surface__body text-center text-sm font-bold text-slate-500">{te ? "లోడ్ అవుతోంది…" : "Loading…"}</div>;
  }

  // A member with no held row is not offered a decision they do not have to make.
  if (!needsAnswer && !done) {
    return (
      <div className="mv-surface mv-surface__body space-y-3">
        <h1 className="text-lg font-black text-maroon">{te ? "లింగం నిర్ధారణ" : "Confirm your gender"}</h1>
        <p className="text-sm text-slate-700">
          {te ? "మీ ప్రొఫైల్ లో ఏమీ నిర్ధారించాల్సిన అవసరం లేదు." : "Nothing on your profile is waiting for you to confirm it."}
        </p>
        <Link href="/me" className="mv-btn inline-flex min-h-11 items-center px-4 text-xs font-black">{te ? "నా ఖాతాకు" : "Back to my account"}</Link>
      </div>
    );
  }

  return (
    <div className="mv-surface mv-surface__body space-y-4">
      <h1 className="text-lg font-black text-maroon">{te ? "లింగం నిర్ధారణ" : "Confirm your gender"}</h1>

      <p className="text-sm text-slate-700">
        {te
          ? "రిజిస్ట్రేషన్ ఫారమ్ లో జరిగిన పొరపాటు వల్ల మీ ప్రొఫైల్ లో లింగం సరిగా నమోదు కాలేదు. ఇందులో మీ తప్పు ఏమీ లేదు."
          : "A registration form fault set this detail on your profile. Nothing you did wrong."}
      </p>

      <p className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm">
        <span className="font-bold">{te ? "ఇప్పుడు నమోదై ఉన్నది" : "Stored now"}: </span>
        <span>{stored === "Bride" ? (te ? "వధువు" : "Bride") : stored === "Groom" ? (te ? "వరుడు" : "Groom") : (te ? "ఏమీ లేదు" : "not set")}</span>
      </p>

      <p className="text-sm font-bold text-slate-800">
        {te ? "మీరు ఏది? మీరు చెప్పినదే రికార్డ్ అవుతుంది." : "Which applies to you? Your answer is what gets recorded."}
      </p>

      <div className="flex flex-wrap gap-3">
        <button type="button" disabled={saving} onClick={() => void answer("Bride")} className="mv-btn min-h-11 px-5 text-sm font-black">
          {te ? "వధువు (Bride)" : "Bride"}
        </button>
        <button type="button" disabled={saving} onClick={() => void answer("Groom")} className="mv-btn min-h-11 px-5 text-sm font-black">
          {te ? "వరుడు (Groom)" : "Groom"}
        </button>
      </div>

      {done && <p role="status" className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900">{done}</p>}
      {error && <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900">{error}</p>}

      <p className="text-[11px] text-slate-500">
        {te
          ? "మీ సమాధానం వల్ల ప్రొఫైల్ ఆటోమేటిక్ గా ఆమోదం పొందదు. ఇది కేవలం మీ వివరం సరిచేసుకోవడానికి మాత్రమే."
          : "Your answer does not approve, reject or publish anything by itself. It only settles what your profile says."}
      </p>
    </div>
  );
}
