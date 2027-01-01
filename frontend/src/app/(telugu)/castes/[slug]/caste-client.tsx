"use client";

import "@/components/community-workspace.css";

/** /castes/[slug] body — neat Telugu / clean English via toggle (SEO shell stays server). */
import Link from "@/components/LocaleLink";
import { CASTES, DISTRICTS, buildSlug } from "@/lib/seo-pages";
import { ALL_CHANNELS, CHANNEL_STATS } from "@/lib/channels";
import { COMMUNITY_MEMBERS } from "@/lib/community-members";
import { TelegramIcon, WhatsAppIcon } from "@/components/BrandIcons";
import { useLang } from "@/lib/lang";
import { stateFullName } from "@/lib/telugu-data";
import { resolveChannelLinks, useChannelDirectoryLinks } from "@/lib/channel-links";

type Caste = {
  key: string; name: string; split?: boolean;
  username?: string; link?: string;
  bride?: { username?: string; link?: string };
  groom?: { username?: string; link?: string };
};
type District = { slug: string; name: string; state: string };
type Chan = {
  key?: string; name?: string; username?: string; link?: string; deepLink?: string;
  desc?: string; routingEligible?: boolean; wave?: number; hashtags?: string[];
};

type FaqItem = { id: string; q: string; a: string };

/**
 * The server's snapshot type, re-exported rather than re-declared.
 *
 * This page used to keep its own hand-copied subset, and the copy drifted: the snapshot
 * gained countsClosed in @/lib/community-snapshot and the page kept compiling against a
 * type that did not have it, so the value was read here (line 143) and the type said it
 * could not exist. One owner for the shape; this page imports it.
 */
import type { SnapshotResult } from "@/lib/community-snapshot";
export type { SnapshotResult };

export default function CasteClient({ caste, role, district, chan, otherChan, faqEn, faqTe, snapshot }: {
  caste: Caste; role: "bride" | "groom"; district: District | null;
  chan: Chan | null; otherChan: Chan | null;
  faqEn?: FaqItem[]; faqTe?: FaqItem[];
  snapshot?: SnapshotResult;
}) {
  const { lang } = useLang();
  const te = lang === "te";
  const channelDirectory = useChannelDirectoryLinks();
  const currentChannel = ALL_CHANNELS.find((item) => item.key === chan?.key);
  const otherChannel = ALL_CHANNELS.find((item) => item.key === otherChan?.key);
  const currentLinks = currentChannel
    ? resolveChannelLinks(currentChannel, channelDirectory)
    : { telegram: "", whatsapp: "", whatsappIsDirect: false };
  const otherLinks = otherChannel
    ? resolveChannelLinks(otherChannel, channelDirectory)
    : { telegram: "", whatsapp: "", whatsappIsDirect: false };
  // One answer per channel, read once. The page used to print a hardcoded
  // "LISTED" badge beside a hero button that said the link was unavailable and a
  // WhatsApp row that said the opposite; a visitor could not tell what was true.
  const telegramListed = Boolean(currentLinks.telegram);
  const whatsappListed = Boolean(currentLinks.whatsapp);
  // An absence is not an action, and it is not a badge either. A community with no
  // channel link used to say so four times on one screen: a hero button, a "NO LINK
  // RECORDED" pill, and two empty pills. The hero now carries a channel action only
  // when there is a link to open, and the sidebar states the absence once, quietly,
  // while the directory-listing disclosure below it stays as written.
  const anyLinkListed = telegramListed || whatsappListed;
  // The names this cluster covers, from the registry's own member aliases. A visitor
  // arrives asking "is my community here", and the answer is this list, not the label.
  // Latin on both locales: these are proper nouns, the same as the channel labels, the
  // "Other castes" chips and the district chips already on this page.
  const memberNames = COMMUNITY_MEMBERS[caste.key] || [];
  const otherRole = role === "bride" ? "groom" : "bride";
  const roleTelugu = role === "bride" ? "పెళ్లి కూతురు (Bride)" : "పెళ్లి కొడుకు (Groom)";
  // The channel label is generated, not written, and it used to hardcode the Latin
  // words Brides and Grooms into a Telugu button. The word now follows the language,
  // the community name stays exactly as it is, and every place that reads the label
  // gets the right word without its own copy of the rule.
  const brideWord = te ? "వధువుల" : "Brides";
  const groomWord = te ? "వరుల" : "Grooms";
  const myChanLabel = `${caste.name} ${role === "bride" ? brideWord : groomWord}`;
  const otherChanLabel = `${caste.name} ${role === "bride" ? groomWord : brideWord}`;
  const roleEn = role === "bride" ? "Bride" : "Groom";
  const where = district ? `${district.name}, ${stateFullName(district.state, te)}` : te ? "తెలంగాణ + ఆంధ్ర ప్రదేశ్" : "Telangana + Andhra Pradesh";
  const sameCasteOtherRole = buildSlug(caste.key, role === "bride" ? "groom" : "bride", district?.slug);

  return (
    <div className="mv-community-workspace min-h-dvh">
      <section className="maroon-gradient text-white">
        <div className="max-w-5xl mx-auto px-4 py-10">
          <h1 className="mt-3 text-2xl md:text-4xl font-bold">
            {te ? <>{caste.name} {role === "bride" ? "వధువు" : "వరుడు"} సంబంధాలు - {district ? district.name : "తెలంగాణ & ఆంధ్ర ప్రదేశ్"}</> : <>{caste.name} {roleEn} Matrimony - {district ? district.name : "TS & AP"}</>}
          </h1>
          <p className="mt-2 text-[13px] md:text-sm opacity-90 telugu max-w-3xl">
            {te ? (
              <>{caste.name} {roleTelugu} సంబంధాలు — {where}. సభ్యులు అందించిన ప్రొఫైల్ వివరాలు; వ్యక్తిగత వివరాలు స్వతంత్రంగా వెరిఫై చేయము. ఫోన్ OTP పూర్తయితే అది ఆ ఫోన్ నంబర్ మాత్రమే నిర్ధారిస్తుంది, DOB వెరిఫికేషన్ కాదు. అంగీకారం తర్వాత సంప్రదింపు వివరాలు పంచుకునే ముందు స్వయంగా నిర్ధారించుకోండి.</>
            ) : (
              <>{caste.name} {roleEn} matches — {where}. Profiles are member-submitted; personal details are not independently verified. Phone OTP, when completed, confirms access to a number—not DOB or identity. Confirm details independently before sharing contact information.</>
            )}
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            <Link href="/register" className="gold-gradient text-maroon font-bold text-sm px-5 py-3 rounded-xl hover-lift">
              {te ? "📝 ఉచితంగా ఎంటర్ చేయండి" : "📝 Register FREE"}
            </Link>
            {telegramListed ? (
              <LocaleAnchor href={currentLinks.telegram} target="_blank" rel="noopener noreferrer" className="bg-white/10 border border-white/25 font-bold text-sm px-5 py-3 rounded-xl">
                📢 {te ? `${myChanLabel} - నమోదైన Telegram లింక్` : `Open the recorded ${myChanLabel} Telegram link`}
              </LocaleAnchor>
            ) : null}
            <Link href="/requests" className="bg-white/10 border border-white/25 font-bold text-sm px-5 py-3 rounded-xl">
              {te ? "💌 రిక్వెస్ట్‌ల డ్యాష్‌బోర్డ్" : "💌 Requests dashboard"}
            </Link>
          </div>
          <div className="mt-4 flex flex-wrap gap-2 text-[11px] font-bold">
            <span className="bg-white/10 border border-white/20 px-3 py-1 rounded-full">{te ? "ఫోన్ OTP (పూర్తయితే) ≠ గుర్తింపు వెరిఫికేషన్" : "Phone OTP (if completed) ≠ identity verification"}</span>
            <span className="bg-white/10 border border-white/20 px-3 py-1 rounded-full">{te ? "పుట్టిన తేదీ సభ్యుడు ఇచ్చినది" : "DOB supplied by member"}</span>
            <span className="bg-white/10 border border-white/20 px-3 py-1 rounded-full">{te ? "ఫోటో గోప్యత నియంత్రణలు ఐచ్ఛికం" : "Optional photo privacy controls"}</span>
            <span className="bg-white/10 border border-white/20 px-3 py-1 rounded-full">{te ? "మొదటి 3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం" : "First 3 requests free"}</span>
            <span className="bg-white/10 border border-white/20 px-3 py-1 rounded-full">{te ? "నిరాకరించిన రిక్వెస్ట్‌లు: క్రెడిట్ రీఫండ్ పాలసీ" : "Declined requests: credit-refund policy"}</span>
          </div>
        </div>
      </section>

      <div className="max-w-5xl mx-auto px-4 py-8 grid md:grid-cols-3 gap-6">
        <div className="md:col-span-2 space-y-6">
          <section aria-labelledby="community-now" className="bg-white rounded-2xl p-5 card-shadow border border-gold/20">
            <h2 id="community-now" className="text-lg font-bold text-maroon">
              {te ? <>ఇప్పుడు ఇక్కడ ఏమి ఉంది?</> : <>What is here right now</>}
            </h2>
            <p className="mt-1 text-[13px] text-gray-700 telugu">
              {/* Four states, each with somewhere to go. "Counts not published" is a
                  different fact from "nobody is here", and the old copy folded them into
                  one apology: a community with an approved member read as a broken page,
                  and the zero state asked the visitor to come back later without telling
                  them how. */}
              {/* Three states, three different facts. "closed" is policy and keeps a
                  sentence. "unavailable" is a refused read and is NOT a sentence inside hub
                  copy: it gets its own panel below, so a visitor is not reading a hub that
                  quietly lost its data layer, and a check can assert that state's content
                  instead of a status code. */}
              {snapshot?.state === "unavailable"
                ? null
                : snapshot?.state === "closed"
                  ? (te ? "ఈ సమాజంలో సభ్యులు ఉన్నారు. లెక్క, ప్రివ్యూ ఇంకా ప్రచురించడం లేదు. ఉచితంగా నమోదు చేసుకుని పూర్తి ప్రొఫైళ్లు చూడండి."
                        : "This community has members. Counts and previews are not published for it yet. Register free to see full profiles.")
                  : snapshot && snapshot.total > 0
                    ? (te ? <><b>{snapshot.total}</b> ఆమోదించిన ప్రొఫైళ్లు ఈ సమాజంలో నమోదు ఉన్నాయి{district ? ` (${district.name})` : ""}.</>
                            : <><b>{snapshot.total}</b> approved profiles are recorded in this community{district ? ` (${district.name})` : ""}.</>)
                    : snapshot
                      ? (te ? "ఈ సమాజంలో ఇప్పుడు ఆమోదించిన ప్రొఫైల్ లేదు. మొదటి ప్రొఫైల్ మీరే అవ్వండి — ఉచితంగా నమోదు చేయండి, స్టాఫ్ రివ్యూ తర్వాత ఇక్కడ కనిపిస్తుంది."
                            : "No approved profile in this community yet. Be the first: register free, and your profile appears here once our staff review approves it.")
                      : null}
            </p>
            {snapshot?.state === "unavailable" ? (
              <div role="status" data-community-unavailable="true"
                className="mt-3 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-[13px] leading-relaxed text-rose-900">
                <div className="font-bold">
                  {te ? "ఈ సమాజం వివరాలు ఇప్పుడు అందుబాటులో లేవు" : "This community's details are unavailable right now"}
                </div>
                <div className="mt-1">
                  {te ? "మా డేటా సేవ ఈ లెక్కను ఇవ్వలేదు. సంఖ్య లేదా ప్రివ్యూ ఏమీ చూపడం లేదు — ఏదైనా సంఖ్య కనిపిస్తే అది నిజమైనది."
                        : "Our data service did not answer for this count, so nothing here is a count or a preview. If a number appears on this page, it came from the data service."}
                </div>
              </div>
            ) : null}
            <p className="mt-1 text-[11px] text-gray-500 telugu">
              {te
                ? "ఇవి పేరు, ఫోటో, సంప్రదింపు వివరాలు లేని సారాంశాలు. పూర్తి ప్రొఫైల్ చూడాలంటే ఉచితంగా రిజిస్టర్ చేసుకోండి. బ్యాడ్జ్ అంటే ఒక తనిఖీ నమోదైంది అని మాత్రమే; అది హామీ కాదు — వివరాలు మీరే నిర్ధారించుకోండి."
                : "These summaries carry no name, photo or contact detail. Register free to see a full profile. A badge means one check was recorded, never a guarantee — confirm details yourself."}
            </p>
            {memberNames.length > 1 ? (
              <p className="mt-2 text-[12px] text-gray-600">
                {te ? <>ఈ పేజీలో ఈ పేర్లు కూడా ఉన్నాయి: <span className="font-semibold text-ink">{memberNames.join(", ")}</span>.</>
                    : <>This page also covers <span className="font-semibold text-ink">{memberNames.join(", ")}</span>.</>}
              </p>
            ) : null}
            {snapshot?.state === "ok" && snapshot.total === 0 ? (
              <Link href="/register" className="mt-2 inline-block maroon-gradient text-white font-bold text-[12px] px-3 py-2 rounded-lg">
                {te ? "ఉచితంగా నమోదు చేయండి →" : "Register free →"}
              </Link>
            ) : null}
            {/* The community's geographic shape belongs with its count, not four cards
                down in the sidebar: on a phone the sidebar is below everything. */}
            <div className="mt-4">
              <div className="text-[12px] font-bold text-maroon">{te ? "జిల్లాల వారీగా" : "By district"}</div>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {DISTRICTS.map((d) => (
                  <Link key={d.slug} href={`/castes/${buildSlug(caste.key, role, d.slug)}`}
                    aria-current={d.slug === district?.slug ? "page" : undefined}
                    className={`text-[11px] rounded-full px-2.5 py-1 border ${
                      d.slug === district?.slug
                        ? "bg-maroon text-white border-maroon"
                        : "bg-cream border-gold/25 hover:border-gold/60"
                    }`}>
                    {d.name}
                  </Link>
                ))}
              </div>
            </div>
            {snapshot?.state === "ok" && snapshot.preview.length > 0 ? (
              <ul className="mt-3 space-y-2">
                {snapshot.preview.map((row, index) => (
                  <li key={index} className="rounded-xl border border-gold/25 bg-cream px-3 py-2 text-[12px]">
                    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 font-semibold text-ink">
                      <span>{role === "bride" ? (te ? "వధువు" : "Bride") : (te ? "వరుడు" : "Groom")}</span>
                      {row.age ? <span>· {row.age}</span> : null}
                      {row.district ? <span>· {row.district}</span> : null}
                      {row.maritalStatus ? <span className="text-gray-600">· {row.maritalStatus}</span> : null}
                    </div>
                    <div className="mt-1 flex flex-wrap gap-1.5 text-[11px] text-gray-600">
                      <span>{row.hasPhoto ? (te ? "ఫోటో ఉంది" : "Photo on file") : (te ? "ఫోటో లేదు" : "No photo")}</span>
                      <span>· {row.selfieRecorded ? (te ? "సెల్ఫీ రివ్యూ నమోదైంది" : "Selfie review recorded") : (te ? "సెల్ఫీ రివ్యూ లేదు" : "No selfie review")}</span>
                      <span>· {row.idRecorded ? (te ? "ID రివ్యూ నమోదైంది" : "ID review recorded") : (te ? "ID రివ్యూ లేదు" : "No ID review")}</span>
                    </div>
                  </li>
                ))}
              </ul>
            ) : null}
          </section>

          <section className="bg-white rounded-2xl p-5 card-shadow border border-gold/20">
            <h2 className="text-lg font-bold text-maroon">
              {te ? <>{caste.name} {role === "bride" ? "వధువుల" : "వరుల"} వివరాలు ఎలా చూడాలి?</>
                  : <>How to see {caste.name} {role === "bride" ? "Brides" : "Grooms"}?</>}
            </h2>
            <ol className="mt-3 space-y-2 text-[13px] text-gray-700 list-decimal list-inside">
              {te ? (
                <>
                  <li><b>ఉచితంగా రిజిస్టర్ చేయండి</b> — వ్యక్తిగత, కుటుంబ, సమాజం / జాతక, విద్య, ప్రాంత వివరాలు మరియు ఫోటో.</li>
                  <li><b>సిబ్బంది ఆమోదం:</b> ప్రొఫైల్‌ను మా సిబ్బంది చూసి ఆమోదిస్తారు; ఆమోదం తర్వాతే అది ఇతరులకు కనిపిస్తుంది.</li>
                  <li><b>💌 ఆసక్తి రిక్వెస్ట్ పంపండి:</b> ఆ వ్యక్తి ఏమన్నా స్పందించాలంటే ఆయన/ఆమె ఖాతా నుంచి చూడాలి; తెలియడం హామీ కాదు.</li>
                  <li><b>✅ ఆ వ్యక్తి అంగీకరిస్తే:</b> మీ రిక్వెస్ట్‌లు పేజీలో సంప్రదింపు వివరాలు కనిపిస్తాయి. వాటిని మీరే స్వయంగా నిర్ధారించుకోండి.</li>
                </>
              ) : (
                <>
                  <li><b>Register FREE</b> — personal, family, community / horoscope, education, location and a photo.</li>
                  <li><b>Staff review:</b> our staff review the profile; it becomes visible to others only after approval.</li>
                  <li><b>💌 Send interest:</b> the other person has to see it and respond; a notification reaching them is not guaranteed.</li>
                  <li><b>✅ If they accept:</b> contact details appear in your Requests page. Confirm them yourself.</li>
                </>
              )}
            </ol>
            <div className="mt-4 flex flex-wrap gap-2">
              <Link href="/register" className="maroon-gradient text-white font-bold text-[13px] px-4 py-2.5 rounded-xl">
                {te ? "ఉచితంగా ఎంటర్ చేయండి" : "Register FREE"}
              </Link>
              <Link href={`/castes/${sameCasteOtherRole}`} className="border border-maroon/30 text-maroon font-bold text-[13px] px-4 py-2.5 rounded-xl">
                {te ? <>{caste.name} {role === "bride" ? "వరులను" : "వధువులను"} చూడండి →</>
                    : <>See {caste.name} {role === "bride" ? "Grooms" : "Brides"} →</>}
              </Link>
            </div>
          </section>

          <section className="bg-white rounded-2xl p-5 card-shadow border border-gold/20">
            <h2 className="text-lg font-bold text-maroon">
              {te ? <>ఈ సమాజం పేజీ ఎలా పనిచేస్తుంది?</> : <>How this community page works</>}
            </h2>
            {caste.split ? (
              <div className="mt-2 bg-white border border-gold/30 rounded-2xl p-3 text-[12px] text-gray-700">
                {te ? (
                  <>⭐ <b>{caste.name} కి వధువు + వరుడు ఛానళ్లు వేర్వేరుగా ఉన్నాయి</b> (కులం ప్రకారం) —{" "}
                    ప్రస్తుతం <b>{myChanLabel}</b> పేజీ చూస్తున్నారు. ఇతర పేజీ: <b>{otherChanLabel}</b>.{" "}
                    <Link className="underline font-bold text-maroon" href={`/castes/${buildSlug(caste.key, otherRole, district?.slug)}`}>
                      {te ? (otherRole === "bride" ? "వధువుల పేజీ చూడండి" : "వరుల పేజీ చూడండి") : (otherRole === "bride" ? "Brides page" : "Grooms page")} చూడండి →
                    </Link></>
                ) : (
                  <>⭐ <b>{caste.name} has separate bride + groom channels</b> (caste-wise) —{" "}
                    you are viewing <b>{myChanLabel}</b>. The other page is <b>{otherChanLabel}</b>.{" "}
                    <Link className="underline font-bold text-maroon" href={`/castes/${buildSlug(caste.key, otherRole, district?.slug)}`}>
                      See {otherRole === "bride" ? "Brides" : "Grooms"} page →
                    </Link></>
                )}
              </div>
            ) : null}
            <p className="mt-2 text-[13px] text-gray-700 leading-relaxed telugu">
              {te ? (
                <>మీ ప్రొఫైల్ ఏ సమాజం గ్రూప్‌కూ ఆటోమేటిక్‌గా పంపబడదు. కులం పేరుతో ఉన్న గ్రూప్‌కు పంపాలంటే <b>మీరు స్వయంగా అంగీకరించాలి</b> — అది డిఫాల్ట్ కాదు. మీరు అంగీకరించినా, బయటి గ్రూప్‌లో పోస్ట్ కనిపిస్తుందని లేదా ఎవరైనా చూస్తారని మేము హామీ ఇవ్వలేము. ఈ సైట్‌లో {CHANNEL_STATS.by_tier.L3_CASTE} సమాజం డైరెక్టరీ ఎంట్రీలు ఉన్నాయి; వాటి బయటి లింక్ అందుబాటును మేము ఆటోమేటిక్‌గా చెక్ చేయము.</>
              ) : (
                <>Your profile is never sent to a community group automatically. A group named for a caste is used only if <b>you explicitly agree</b> — that is not a default. Even then we cannot promise a post reaches an outside group or that anyone sees it. This site lists {CHANNEL_STATS.by_tier.L3_CASTE} community directory entries; we do not check their external links automatically.</>
              )}
            </p>
            <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
              {(chan?.hashtags || []).slice(0, 6).map((h) => (
                <span key={h} className="bg-cream border border-gold/30 px-2 py-0.5 rounded-full text-gray-700">{h}</span>
              ))}
            </div>
          </section>
        </div>

        <aside className="space-y-4">
          <div className="bg-navy text-white rounded-2xl p-5 card-shadow">
            {/* The title and the status badge wrap rather than squeeze: at 1280 the badge's text
                range ended 5.59 px past the card's right edge (card 821.33..1135.98, badge text to
                1141.58) because the row could not reflow and the badge's own box was 139 px client
                against 164 px scroll. Clipping the badge would have hidden the overflow and left the
                row just as tight, and the badge is a status a visitor has to be able to read. */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-bold leading-tight min-w-0 break-words">{myChanLabel}</div>
              {anyLinkListed ? (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full whitespace-nowrap max-w-full bg-white/10 text-white/80">
                  {te ? "లింక్ నమోదైంది" : "LINK RECORDED"}
                </span>
              ) : null}
            </div>
            <div className="mt-3 space-y-2">
              {telegramListed ? (
                <LocaleAnchor href={currentLinks.telegram} target="_blank" rel="noopener noreferrer"
                  className="flex items-center justify-center gap-2 w-full bg-[#229ED9] text-white font-bold text-[13px] py-2.5 rounded-xl shadow-soft hover:brightness-110 active:scale-[0.97] transition">
                  <TelegramIcon className="w-4 h-4" mono />
                  {te ? "నమోదైన Telegram లింక్ తెరవండి" : "Open the recorded Telegram link"}
                </LocaleAnchor>
              ) : null}
              {whatsappListed ? (
                <LocaleAnchor href={currentLinks.whatsapp} target="_blank" rel="noopener noreferrer"
                  className="flex items-center justify-center gap-2 w-full bg-gradient-to-r from-[#128C4A] to-[#20bd5a] text-white font-bold text-[13px] py-2.5 rounded-xl shadow-soft hover:brightness-105 active:scale-[0.97] transition"
                  title={te ? "బయటి WhatsApp లింక్; అందుబాటు చెక్ చేయం" : "External WhatsApp link; availability is not checked"}>
                  <WhatsAppIcon className="w-4 h-4" mono />
                  {currentLinks.whatsappIsDirect
                    ? (te ? "లిస్టు చేసిన WhatsApp ఛానల్ తెరవండి" : "Open listed WhatsApp channel")
                    : (te ? "WhatsApp support తెరవండి" : "Open WhatsApp support")}
                </LocaleAnchor>
              ) : null}
              {otherLinks.telegram ? (
                <LocaleAnchor href={otherLinks.telegram} target="_blank" rel="noopener noreferrer"
                  className="flex items-center justify-center gap-2 w-full border border-white/25 text-white font-bold text-[12px] py-2 rounded-xl hover:bg-white/10 transition">
                  <TelegramIcon className="w-3.5 h-3.5" mono />
                  {te ? `${otherChanLabel} — నమోదైన Telegram లింక్` : `${otherChanLabel} — listed Telegram link`}
                </LocaleAnchor>
              ) : null}
              {!anyLinkListed ? (
                <p className="text-[12px] leading-relaxed text-white/75">
                  {te ? "ఈ సమాజానికి ఛానల్ లింక్ ఇంకా నమోదు కాలేదు." : "This community's channel link is not recorded yet."}
                </p>
              ) : null}
            </div>
            <p className="mt-2 text-[10px] leading-relaxed opacity-70">{te ? "లింకులు డైరెక్టరీలో ఉన్నవి మాత్రమే; బయటి అందుబాటు చెక్ చేయం." : "Links are directory listings; external availability is not checked."}</p>
            <Link href="/channels" className="mt-3 block text-center text-[11px] underline underline-offset-2 opacity-80 hover:opacity-100">
              {te ? <>అన్ని {CHANNEL_STATS.total} ఛానళ్లు →</> : <>All {CHANNEL_STATS.total} channels →</>}
            </Link>
          </div>

          <RelatedCastes te={te} casteKey={caste.key} role={role} districtSlug={district?.slug} />

          <div className="bg-white rounded-2xl p-5 card-shadow border border-gold/20">
            <div className="font-bold text-maroon text-[14px]">
              {te ? "పారదర్శక ధరలు (Direct Connect Pricing)" : "Transparent Pricing (Direct Connect)"}
            </div>
            <ul className="mt-2 text-[12px] text-gray-700 space-y-1">
              <li>{te ? <>🎁 మొదటి <b>3 ఆసక్తి రిక్వెస్ట్‌లు ఉచితం</b></> : <>🎁 First <b>3 interest requests FREE</b></>}</li>
              <li>{te ? "పెయిడ్ ప్లాన్ ధరలు ధరల పేజీలో ఉన్నాయి; చెల్లింపు ఇంకా తెరవలేదు — ధరలు సూచన కోసం మాత్రమే." : "Paid plan prices are on the pricing page; paid checkout has not opened yet, so they are shown for reference only."}</li>
            </ul>
            <Link href="/pricing" className="mt-3 block text-center maroon-gradient text-white font-bold text-[12px] py-2.5 rounded-xl">
              {te ? "ప్లాన్లు చూడండి →" : "See plans →"}
            </Link>
          </div>
        </aside>
      </div>

      <section className="max-w-5xl mx-auto px-4 pb-10">
        <div className="bg-white rounded-2xl p-5 card-shadow border border-gold/20">
          <h2 className="text-lg font-bold text-maroon">{caste.name} {te ? (role === "bride" ? "వధువు" : "వరుడు") : roleEn} - {te ? "తరచుగా అడిగే ప్రశ్నలు" : "FAQ"}</h2>
          {/* Same copy the server emitted as FAQPage JSON-LD, in the reader's language. */}
          <div className="mt-3 divide-y divide-gold/15">
            {(te ? faqTe : faqEn)?.map((item) => (
              <details key={item.id} className="group py-3">
                <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 text-[13px] font-bold text-ink">
                  <span className={te ? "telugu" : ""}>{item.q}</span>
                </summary>
                <p className={`mt-2 text-[13px] leading-relaxed text-gray-600 ${te ? "telugu" : ""}`}>{item.a}</p>
              </details>
            ))}
          </div>
          <p className="mt-3 text-[11px] text-gray-500">
            {te
              ? "ఈ సమాధానాలు సైట్ నిబంధనలకు అనుగుణంగా ఉంటాయి; ఖచ్చితమైన ధరలు, రీఫండ్ పాలసీ /pricing, /refund పేజీలలో చూడండి."
              : "These answers follow current site rules; exact pricing and refund terms are shown on /pricing and /refund."}
          </p>
        </div>
      </section>
    </div>
  );
}


function RelatedCastes({ te, casteKey, role, districtSlug }: {
  te: boolean; casteKey: string; role: "bride" | "groom"; districtSlug?: string;
}) {
  const related = CASTES.filter((c) => c.key !== casteKey).slice(0, 10);
  return (
    <div className="bg-white rounded-2xl p-5 card-shadow border border-gold/20">
      <div className="font-bold text-maroon text-[14px]">{te ? "వేరే కులాలు" : "Other castes"}</div>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {related.map((c) => (
          <Link key={c.key} href={`/castes/${buildSlug(c.key, role, districtSlug)}`}
            className="text-[11px] bg-cream border border-gold/25 rounded-full px-2.5 py-1">
            {c.name}
          </Link>
        ))}
      </div>
      <Link href="/castes" className="mt-3 block text-[12px] font-bold text-maroon underline">
        {te ? "సమాజం డైరెక్టరీ చూడండి →" : "Browse community directory →"}
      </Link>
    </div>
  );
}

import LocaleAnchor from "@/components/LocaleAnchor";
