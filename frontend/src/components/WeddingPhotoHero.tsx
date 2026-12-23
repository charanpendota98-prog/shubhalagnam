"use client";

import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { populationLabel, useLiveStats } from "@/lib/live-stats";
import HomeMatchSearch from "@/components/HomeMatchSearch";
import HeroBackdrop from "@/components/HeroBackdrop";
import FaithBand from "@/components/FaithBand";
import { HOME_HERO_SCENE } from "@/lib/wedding-scenes";

/**
 * Home hero.
 *
 * One full-bleed wedding scene behind the copy, a slow camera move over it where the visitor's
 * connection and motion preference allow (see HeroBackdrop), the three communities as cards, then
 * the search. Phones get the communities before the search so the first screen names all three
 * faiths instead of only the one the hero happens to show; the desktop copy of the band sits
 * below the hero. The two copies exist only because the desktop band's position depends on
 * sitting outside the hero section, and moving it inside would change the hero photo height
 * above 767px.
 *
 * The old three-frame collage (WeddingHeroMotion) is no longer on this page: it was the jasmine
 * close-up pair the user rejected, and the full-bleed scene replaced it. The component and its
 * files stay in the repo.
 */
export default function WeddingPhotoHero() {
  const te = useLang().lang === "te";
  /* The population line is the only place a member count may appear on this
     page, and it comes from the backend through useLiveStats. populationLabel
     returns "" below COUNT_VISIBLE_FROM, so a small true number renders
     nothing at all rather than arguing against the product. */
  const population = populationLabel(useLiveStats(), te ? "te" : "en");
  return (
    <>
      <section className="wedding-editorial wedding-editorial--cinema" aria-label={te ? "మన వివాహ పరిచయ ప్లాట్ఫారమ్" : "Mana Vivaha matrimony introductions"}>
        <HeroBackdrop scene={HOME_HERO_SCENE} />
        <div className="wedding-editorial__intro">
          <div className="wedding-editorial__edition" aria-hidden="true">
            <span>01 /</span>
            <span>MANA VIVAHA</span>
          </div>
          <p className="wedding-eyebrow">
            {te ? "మన వివాహ" : "MANA VIVAHA"} <span aria-hidden="true"> / </span> {te ? "తెలుగు హృదయాల కోసం" : "FOR TELUGU HEARTS"}
          </p>
          {/* Phones: the name, and nothing else, above the H1. The phone composition hides the
              eyebrow above (it carries a tagline, and the phone keeps decoration after the task),
              which left the name nowhere above the fold on either home page. A visitor who has
              never seen the mark should know whose site this is before the hero copy works. */}
          <p className="wedding-editorial__brand-eyebrow">{te ? "మన వివాహ" : "Mana Vivaha"}</p>
          <h1>
            {te ? "పెళ్లి సంబంధాలు." : "Marriage alliances."}
            <br />
            <span>{te ? "ఒక మంచి పరిచయం." : "A good beginning."}</span>
          </h1>
          <p className="wedding-editorial__lead">
            {te
              ? "మొదటి పరిచయం నుంచి మీ కుటుంబ ప్రయాణం వరకు. సభ్యులు ఇచ్చిన వివరాలను చెక్ చేయండి; నచ్చితే ఆసక్తి చెప్పండి."
              : "Make room for a meaningful introduction. Review the details members share, then send an interest when you feel ready."}
          </p>
          <div className="wedding-editorial__actions">
            <Link className="wedding-primary" href="/register">
              {te ? "ఉచిత ప్రొఫైల్ క్రియేట్ చేయండి" : "Create your free profile"}{" "}
              <svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14" fill="none" focusable="false">
                <path d="M3.5 10.5 10.5 3.5M5 3.5h5.5V9" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </Link>
            <Link className="wedding-text-link" href="/matches">
              {te ? "సంబంధాలు చూడండి" : "Explore profiles"} <span aria-hidden="true">→</span>
            </Link>
          </div>
          <p className="wedding-editorial__terms">
            {te ? "ఉచితంగా రిజిస్టర్ చేసుకోండి · మొదటి 3 ఆసక్తి రిక్వెస్ట్లు ఉచితం" : "Free registration · First 3 interest requests free"}
          </p>
          {population && <p className="wedding-editorial__population">{population}</p>}
          <div className="wedding-editorial__principles">
            <span>{te ? "మీ గోప్యత ఎంపికలు" : "Your privacy choices"}</span>
            <span>{te ? "సభ్యుని అంగీకరించాక సంప్రదింపు వివరాలు" : "Contact after owner acceptance"}</span>
          </div>
        </div>
        <p className="wedding-editorial__caption">
          <span>MANA VIVAHA</span>
          <em>{te ? "పెళ్లి రోజు నుంచి ఒక నెమ్మది క్షణం." : "A quiet moment from a wedding day."}</em>
        </p>
        {/* The first-screen copy: in view at 390, so its thumbnails are not lazy. */}
        <FaithBand className="faith-band--phones" priority />
        <div className="wedding-editorial__search">
          <span className="wedding-editorial__search-number" aria-hidden="true">
            02
          </span>
          <div>
            <span className="wedding-eyebrow">{te ? "మీ పరిచయ ప్రయాణం" : "BEGIN YOUR SEARCH"}</span>
            <p>{te ? "మొదటి అడుగు, మీ ఎంపిక." : "Start with what matters to you."}</p>
          </div>
          <HomeMatchSearch />
        </div>
      </section>
      <FaithBand className="faith-band--desktop" />
    </>
  );
}
