"use client";

/**
 * One card for a visitor who has not signed in.
 *
 * It renders exactly the fields the server publishes anonymously
 * (_public_teaser in backend/main.py): age, gender, marital status, district,
 * state, review badges and — only when the member left the photo-public setting
 * on — their approved photo. Name, community, education, occupation, salary and
 * contact are member data and are never part of this payload.
 */
import { BadgeCheck, Cake, Lock, MapPin, Mic } from "lucide-react";
import { apiDisplayMessage } from "@/lib/api";

export type PublicTeaser = {
  profile_for?: string;
  gender?: string;
  age?: number | string | null;
  marital_status?: string;
  district?: string;
  state?: string;
  has_photo?: boolean;
  photo_url?: string;
  has_voice?: boolean;
  selfie_verified?: boolean;
  id_verified?: boolean;
  teaser?: boolean;
};

const GENDER_LABEL: Record<string, { te: string; en: string }> = {
  Bride: { te: "వధువు", en: "Bride" },
  Groom: { te: "వరుడు", en: "Groom" },
};

export function genderLabel(gender: string | undefined, te: boolean): string {
  const known = GENDER_LABEL[String(gender || "")];
  if (known) return te ? known.te : known.en;
  return te ? "ప్రొఫైల్" : "Profile";
}

export default function PublicProfileTeaser({
  row,
  te,
  footer,
  className = "",
}: {
  row: PublicTeaser;
  te: boolean;
  footer?: React.ReactNode;
  className?: string;
}) {
  const district = te ? String(row.district || "") : apiDisplayMessage({ message_en: row.district }, false, "");
  const state = te ? String(row.state || "") : apiDisplayMessage({ message_en: row.state }, false, "");
  const marital = te
    ? String(row.marital_status || "")
    : apiDisplayMessage({ message_en: row.marital_status }, false, "");
  const photo = String(row.photo_url || "");
  const reviewed = Boolean(row.id_verified || row.selfie_verified);
  const age = row.age !== undefined && row.age !== null && String(row.age).trim() !== ""
    ? `${row.age} ${te ? "సం." : "yrs"}`
    : "";

  return (
    <article
      className={`flex h-full min-w-0 flex-col overflow-hidden rounded-2xl border border-[#7A0C2E]/12 bg-white shadow-sm ${className}`}
      aria-label={`${genderLabel(row.gender, te)}${age ? ", " + age : ""}${district ? ", " + district : ""}`}
    >
      <div className="relative aspect-[4/5] w-full overflow-hidden bg-gradient-to-br from-[#7A0C2E]/12 via-[#FFF3E0] to-[#B8860B]/20">
        {photo ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={photo}
            alt={te ? "సభ్యుడు పంచుకున్న ఫోటో" : "Photo shared by the member"}
            loading="lazy"
            decoding="async"
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center gap-1.5 text-[#7A0C2E]/70">
            <span aria-hidden="true" className="text-3xl">{row.gender === "Groom" ? "🤵" : row.gender === "Bride" ? "👰" : "👤"}</span>
            <span className={`flex items-center gap-1 rounded-full bg-white/70 px-2 py-0.5 text-[10px] font-bold ${te ? "telugu" : ""}`}>
              <Lock aria-hidden="true" className="h-3 w-3" />
              {te ? "ఫోటో ప్రైవేట్" : "Photo private"}
            </span>
          </div>
        )}
        {reviewed && (
          <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full bg-emerald-700/90 px-2 py-0.5 text-[10px] font-bold text-white">
            <BadgeCheck aria-hidden="true" className="h-3 w-3" />
            {te ? "రివ్యూ చేశారు" : "Reviewed"}
          </span>
        )}
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-1 p-3">
        <p className={`text-[13px] font-bold text-[#7A0C2E] ${te ? "telugu" : ""}`}>
          {[genderLabel(row.gender, te), age].filter(Boolean).join(" · ")}
        </p>
        {marital && (
          <p className={`text-[11px] leading-snug text-slate-600 ${te ? "telugu" : ""}`}>{marital}</p>
        )}
        {row.has_voice && (
          // The member recorded a voice note and left it open to members. A visitor cannot
          // play it - member media is served to signed-in members only - so this states the
          // opt-in instead of rendering a control whose request would be refused.
          <p className={`flex items-center gap-1 text-[11px] leading-snug text-slate-600 ${te ? "telugu" : ""}`}>
            <Mic aria-hidden="true" className="h-3 w-3 shrink-0" />
            {te ? "వాయిస్ పరిచయం ఉంది — లాగిన్ అయ్యాక వినవచ్చు" : "Voice intro available — sign in to hear it"}
          </p>
        )}
        {(district || state) && (
          <p className={`flex items-center gap-1 text-[11px] leading-snug text-slate-500 ${te ? "telugu" : ""}`}>
            <MapPin aria-hidden="true" className="h-3 w-3 shrink-0" />
            <span className="min-w-0 break-words">{[district, state].filter(Boolean).join(", ")}</span>
          </p>
        )}
        {age === "" && !marital && !district && (
          <p className="flex items-center gap-1 text-[11px] text-slate-500">
            <Cake aria-hidden="true" className="h-3 w-3" />
            {te ? "వివరాలు సభ్యులకే" : "Details for members"}
          </p>
        )}
        {footer}
      </div>
    </article>
  );
}
