"use client";

import { Heart, Home, Lock, MessageCircle, ShieldCheck, User, Wallet, X } from "lucide-react";
import { useLang } from "@/lib/lang";

/**
 * Home hero product preview: a phone showing one match card, the way a member
 * sees it after logging in.
 *
 * Why a locked card and not a profile: there are no approved member profiles to
 * show, and inventing a person - a stock face, a generated face, or a made-up
 * name and age - would misrepresent the site to the first visitor who reads it.
 * So the card shows the product's real shape (a photo area, the interest
 * actions, the review note) with the member's own content behind a lock and a
 * plain line saying it appears after login, which is true today. The photo
 * behind the blur is the site's own jasmine artwork, never a person, so nothing
 * here can be mistaken for a member or for a photograph we do not have rights to.
 *
 * Stills only, no video: the hero is the first paint on a phone and a clip there
 * is a downgrade. The only motion is a slow CSS float, off under reduced motion.
 */
export default function HeroProductPreview() {
  const te = useLang().lang === "te";
  return (
    <aside className="hero-preview">
      <div className="hero-preview__glow" aria-hidden="true" />
      <div
        className="hero-preview__phone"
        role="img"
        aria-label={
          te
            ? "మన వివాహ యాప్‌లో ఒక సంబంధం కార్డు; సభ్యుల ఫోటో, వివరాలు లాగిన్ తర్వాత కనిపిస్తాయి"
            : "A match card in the Mana Vivaha app; the member's photo and details appear after login"
        }
      >
        <div className="hero-preview__screen" aria-hidden="true">
          <div className="hero-preview__bar">
            <span className="hero-preview__mark">మ</span>
            <strong>మన వివాహ</strong>
            <span className="hero-preview__bar-spacer" />
            <Heart className="hero-preview__bar-icon" size={15} strokeWidth={2.4} />
          </div>

          <div className="hero-preview__card">
            <div className="hero-preview__photo">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/editorial/mana-neutral-still.webp" alt="" />
              <div className="hero-preview__lock">
                <Lock size={16} strokeWidth={2.4} />
                <span>{te ? "ఫోటో లాగిన్ తర్వాత" : "Photo after login"}</span>
              </div>
            </div>
            <div className="hero-preview__meta">
              <span className="hero-preview__kicker">{te ? "సభ్యుల ప్రొఫైల్" : "Member profile"}</span>
              <span className="hero-preview__hidden" />
              <span className="hero-preview__hidden hero-preview__hidden--short" />
            </div>
            <div className="hero-preview__actions">
              <span className="hero-preview__pill hero-preview__pill--no">
                <X size={13} strokeWidth={2.8} /> {te ? "వద్దు" : "Not now"}
              </span>
              <span className="hero-preview__pill hero-preview__pill--yes">
                <Heart size={13} strokeWidth={2.6} /> {te ? "ఆసక్తి" : "Interest"}
              </span>
            </div>
          </div>

          <div className="hero-preview__peek" />

          <p className="hero-preview__note">
            <ShieldCheck size={14} strokeWidth={2.4} />
            <span>{te ? "చెక్ చేసిన ప్రొఫైల్స్ మాత్రమే" : "Reviewed profiles only"}</span>
          </p>

          <div className="hero-preview__tabs">
            <span className="hero-preview__tab is-on"><Home size={15} strokeWidth={2.3} /><i /></span>
            <span className="hero-preview__tab"><Heart size={15} strokeWidth={2.3} /><i /></span>
            <span className="hero-preview__tab"><MessageCircle size={15} strokeWidth={2.3} /><i /></span>
            <span className="hero-preview__tab"><Wallet size={15} strokeWidth={2.3} /><i /></span>
            <span className="hero-preview__tab"><User size={15} strokeWidth={2.3} /><i /></span>
          </div>
        </div>
      </div>
    </aside>
  );
}
