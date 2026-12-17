"use client";

import "@/components/editorial-workspace.css";

import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import HeroBackdrop from "@/components/HeroBackdrop";
import { BLOG_ARTICLES, type BlogArticle } from "@/lib/blog";

export default function ArticleContent({ article }: { article: BlogArticle }) {
  const { lang } = useLang();
  const te = lang === "te";
  const sections = te ? article.sections : article.sectionsEn;
  /* Brand-anchored internal links: every guide points at the page that explains
     what this site is, and at the site itself, in the brand's own words. The
     other guides are linked by their own titles, which is what a reader would
     search for. */
  const otherGuides = BLOG_ARTICLES.filter((a) => a.slug !== article.slug).slice(0, 3);

  return (
    <div lang={te ? "te-IN" : "en-IN"} className="mv-editorial-workspace mx-auto max-w-3xl px-4 py-8 sm:py-12">
      <nav className="text-xs text-slate-500" aria-label={te ? "నావిగేషన్ మార్గం" : "Breadcrumb"}>
        <Link href="/" className="rounded-sm hover:text-maroon focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
          {te ? "హోమ్" : "Home"}
        </Link>
        <span aria-hidden="true"> / </span>
        <Link href="/blog" className="rounded-sm hover:text-maroon focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
          {te ? "సలహాలు" : "Guides"}
        </Link>
      </nav>

      <article className="mt-4 rounded-[2rem] border border-gold/25 bg-white p-5 shadow-sm sm:p-9">
        <header className="art-hero">
          <HeroBackdrop scene="blog-article-lunch" />
          <p className={`text-xs font-bold text-gold-deep ${te ? "telugu" : ""}`}>
            {te ? `మన వివాహ గైడ్ • ${article.readMinutes} నిమిషాలు` : `Mana Vivaha Guide • ${article.readMinutes}-minute read`}
          </p>
          <h1 className={`mt-2 text-3xl font-extrabold leading-[1.4] text-maroon sm:text-4xl ${te ? "telugu" : ""}`}>
            {te ? article.title : article.titleEn}
          </h1>
          <p className={`mt-4 text-base leading-8 text-slate-700 ${te ? "telugu" : ""}`}>
            {te ? article.intro : article.introEn}
          </p>
          <p className="mt-3 text-[11px] text-slate-400">
            {te ? "తాజా నవీకరణ:" : "Updated:"} {article.updated}
          </p>
        </header>

        <div className="mt-7 space-y-9">
          {sections.map((section) => (
            <section key={section.heading}>
              <h2 className={`text-xl font-extrabold leading-8 text-maroon ${te ? "telugu" : ""}`}>
                {section.heading}
              </h2>
              {section.paragraphs.map((paragraph, index) => (
                <p key={`${section.heading}-${index}`} className={`mt-3 text-[15px] leading-8 text-slate-700 ${te ? "telugu" : ""}`}>
                  {paragraph}
                </p>
              ))}
              {section.tips ? (
                <ul className="mt-4 grid gap-2 rounded-2xl bg-amber-50 p-4 sm:grid-cols-2">
                  {section.tips.map((tip) => <li key={tip} className="text-sm font-semibold text-slate-700">✓ {tip}</li>)}
                </ul>
              ) : null}
            </section>
          ))}
        </div>

        <aside className="mt-10 rounded-2xl bg-maroon p-5 text-center text-white">
          <p className={`font-bold ${te ? "telugu" : ""}`}>
            {te ? "గౌరవంగా, సురక్షితంగా మీ సంబంధం వెతకండి" : "Search for a match with care and respect"}
          </p>
          <p className={`mx-auto mt-2 max-w-xl text-sm leading-6 text-white/80 ${te ? "telugu" : ""}`}>
            {te
              ? "ప్రొఫైల్స్ సభ్యులు ఇచ్చిన వివరాలపై ఆధారపడతాయి. పర్సనల్‌గా వెరిఫై చేయండి; రిజల్ట్స్ లేదా రిప్లైలకు హామీ లేదు."
              : "Profiles contain member-submitted information. Verify details independently; matches and responses are not guaranteed."}
          </p>
          <div className="mt-4 flex flex-wrap justify-center gap-2">
            <Link href="/register" className="inline-flex min-h-11 items-center justify-center rounded-xl bg-gold px-4 py-3 text-sm font-bold text-maroon focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">
              {te ? "ఉచిత రిజిస్టర్" : "Register for free"}
            </Link>
            <Link href="/matches" className="inline-flex min-h-11 items-center justify-center rounded-xl border border-white/40 px-4 py-3 text-sm font-bold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">
              {te ? "సంబంధాలు చూడండి" : "Browse matches"}
            </Link>
          </div>
        </aside>

        <nav className="mt-8 border-t border-gold/25 pt-5" aria-label={te ? "సంబంధిత లింకులు" : "Related links"}>
          <p className={`text-sm font-extrabold text-maroon ${te ? "telugu" : ""}`}>
            {te ? "ఇవి కూడా చదవండి" : "Read next"}
          </p>
          <ul className="mt-3 space-y-2 text-sm">
            <li>
              <Link href="/about" className="rounded-sm font-semibold text-maroon underline underline-offset-4 hover:text-maroon-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
                {te ? "మన వివాహ (Mana Vivaha) అంటే ఏమిటి?" : "What Mana Vivaha (మన వివాహ) is"}
              </Link>
            </li>
            <li>
              <Link href="/" className="rounded-sm font-semibold text-maroon underline underline-offset-4 hover:text-maroon-deep focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
                {te ? "మన వివాహ — తెలుగు మ్యాట్రిమోనీ హోమ్" : "Mana Vivaha — Telugu matrimony home"}
              </Link>
            </li>
            {otherGuides.map((guide) => (
              <li key={guide.slug}>
                <Link href={`/blog/${guide.slug}`} className="rounded-sm text-slate-700 underline underline-offset-4 hover:text-maroon focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon">
                  {te ? guide.title : guide.titleEn}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </article>

      <Link href="/blog" className={`mt-6 inline-block rounded-sm text-sm font-bold text-maroon focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-maroon ${te ? "telugu" : ""}`}>
        {te ? "← అన్ని తెలుగు guides" : "← All guides"}
      </Link>
    </div>
  );
}
