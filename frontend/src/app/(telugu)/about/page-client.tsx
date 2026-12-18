"use client";
import "@/components/trust-workspace.css";

/**
 * /about — what Mana Vivaha is, who it serves, how verification actually works, and what the
 * site does not claim.
 *
 * Every statement here is a fact of the product as it is built today: staff review before a
 * profile is shown, badges that record one check rather than a score, no stored full ID
 * numbers, and paid checkout still closed. There is deliberately no founding story, no
 * member count and no promise of a match, because none of those can be backed from the site.
 */
import Link from "@/components/LocaleLink";
import { useLang } from "@/lib/lang";
import { SITE_CONFIG } from "@/lib/site-config";
import { POLICY_SUPPORT_EMAIL } from "@/lib/policy-facts";

export default function AboutPage() {
  const { lang } = useLang();
  const te = lang === "te";
  const t = (tel: string, en: string) => (te ? tel : en);

  return (
    <div className="mv-trust-workspace max-w-3xl mx-auto px-4 py-8 pb-36">
      <h1 className="text-2xl md:text-3xl font-extrabold text-[#7A0C2E] telugu">
        {t("మన వివాహ గురించి", "About Mana Vivaha")}
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-gray-700 telugu">
        {t(
          "మన వివాహ తెలంగాణ, ఆంధ్రప్రదేశ్ కుటుంబాల కోసం ఒక తెలుగు మ్యాట్రిమోనీ సైట్, చిరునామా manavivaha.in. ఈ సైట్ ఏమి చేస్తుంది, ఇక్కడ వెరిఫికేషన్ నిజంగా ఎలా జరుగుతుంది, మేము ఏమి చెప్పుకోము అనేది ఈ పేజీలో వివరంగా ఉంది. ఇది స్వతంత్ర సైట్; ఇదే పేరుతో లేదా దగ్గర పేరుతో నడిచే ఏ మ్యారేజ్ బ్యూరో లేదా సైట్‌తో మాకు సంబంధం లేదు.",
          "Mana Vivaha (మన వివాహ) is a Telugu matrimony website for families in Telangana and Andhra Pradesh, at manavivaha.in. This page explains what the site does, how verification here actually works, and what it does not claim. It is an independent site and is not part of, or affiliated with, any marriage bureau or website that uses a similar name."
        )}
      </p>

      <Section title={t("మన వివాహ అంటే ఏమిటి", "What Mana Vivaha is")}>
        <p>
          {t(
            "సభ్యులు తాము ఇవ్వాలనుకున్న వివరాలతో ప్రొఫైల్ పెట్టుకుంటారు, కుటుంబం ఇష్టాల ప్రకారం ప్రొఫైల్స్ వెతుకుతారు, ఫిల్టర్ చేస్తారు, నచ్చినప్పుడు ఆసక్తి తెలియజేస్తారు. ప్రొఫైల్ ఇతర సభ్యులకు కనిపించే ముందు మా స్టాఫ్ రివ్యూ చేస్తారు. అవతలి వ్యక్తి ఒప్పుకున్న తర్వాతే సంప్రదింపు వివరాలు ఖాతాలో కనిపిస్తాయి.",
            "A member creates a profile with the details they choose to share, searches and filters profiles using the family's preferences, and sends an interest when they want to be introduced. Our staff reviews a profile before it is shown to other members, and contact details appear in the account only after the other person accepts."
          )}
        </p>
      </Section>

      <Section title={t("ఎవరి కోసం", "Who it serves")}>
        <p>
          {t(
            "తెలంగాణ, ఆంధ్రప్రదేశ్‌లోని తెలుగు కుటుంబాల కోసం, ఇంటికి దూరంగా ఉన్న తెలుగు కుటుంబాల కోసం మన వివాహ తయారైంది. రిజిస్ట్రేషన్‌లో హిందూ, ముస్లిం, క్రిస్టియన్ సమాజాలు ఉన్నాయి. కుటుంబాలు సంబంధం ఎంచుకునేటప్పుడు చూసే జిల్లా, సమాజం, చదువు, ఉద్యోగం వివరాలు ఇందులో ఉంటాయి.",
            "Mana Vivaha is built for Telugu families in Telangana and Andhra Pradesh, and for Telugu families living away from home who want a match within their community. Registration covers the Hindu, Muslim and Christian communities, with the district, community, education and job details a family actually uses when it shortlists a match."
          )}
        </p>
      </Section>

      <Section title={t("వెరిఫికేషన్ నిజంగా ఎలా జరుగుతుంది", "How verification actually works")}>
        <ul>
          <li>
            {t(
              "ప్రొఫైల్‌పై ఉన్న ప్రతి బ్యాడ్జ్, సభ్యులు ఇచ్చిన దాన్ని మా స్టాఫ్ మాన్యువల్‌గా రివ్యూ చేసిన తర్వాతే వేస్తారు: సెల్ఫీ రివ్యూ, ID రివ్యూ, లేదా ఫోన్ చెక్.",
              "Each badge on a profile is added by our staff after a manual review of what the member submitted: a selfie review, an ID review, or a phone check."
            )}
          </li>
          <li>
            {t(
              "బ్యాడ్జ్ అంటే ఆ ఖాతాకు ఒక చెక్ రికార్డ్ అయింది అని మాత్రమే. అది స్కోర్ కాదు, గుర్తింపుకు హామీ కూడా కాదు.",
              "A badge means one check was recorded for that account. It is not a score and it is not an identity guarantee."
            )}
          </li>
          <li>
            {t(
              "బ్యాడ్జ్ లేని ప్రొఫైల్‌కు ఎలాంటి చెక్ రికార్డ్ లేదు. అది సాధారణమే; బ్యాడ్జ్ లేకపోవడం ఏదీ నిరూపించదు.",
              "A profile with no badge has no recorded check at all. That is common, and it proves nothing either way."
            )}
          </li>
          <li>
            {t(
              "మేము కృత్రిమ ట్రస్ట్ స్కోర్‌లు లెక్కించము, పూర్తి ఆధార్ లేదా PAN నంబర్‌ను ప్లెయిన్ టెక్స్ట్‌లో స్టోర్ చేయము.",
              "We never calculate synthetic trust scores, and we never store a full Aadhaar or PAN number in plaintext."
            )}
          </li>
          <li>
            {t(
              "సభ్యులు టైప్ చేసేది అంతా వాళ్లే ఇచ్చినది, విడిగా వెరిఫై చేయము: పేరు, పుట్టిన తేదీ, ఆదాయం, కుటుంబ వివరాలు, వైవాహిక స్థితి, జాతకం, మరియు రివ్యూకి పంపని ఏ ఫోటో అయినా.",
              "Everything a member types is member-submitted and is not independently verified: name, date of birth, income, family details, marital status and horoscope, and any photo that was never sent for review."
            )}
          </li>
        </ul>
        <p className="mt-3">
          {t("ప్రతి బ్యాడ్జ్ ఏమి రికార్డ్ చేస్తుందో వెరిఫికేషన్ పేజీలో వివరంగా ఉంది. ", "The verification page explains each badge and what it records. ")}
          <Link href="/verify" className="font-semibold text-[#7A0C2E] underline underline-offset-2">
            {t("వెరిఫికేషన్, బ్యాడ్జ్‌లు", "Verification and badges")}
          </Link>
        </p>
      </Section>

      <Section title={t("ఈరోజు ఖర్చు ఎంత", "What it costs today")}>
        <p>
          {t(
            "రిజిస్ట్రేషన్ ఉచితం, మొదటి మూడు ఆసక్తి రిక్వెస్ట్‌లు కూడా ఉచితం. పెయిడ్ చెక్అవుట్ ఇంకా తెరవలేదు, కాబట్టి ఈరోజు ఇక్కడ ఏదీ కొనలేరు. మన వివాహ క్రెడిట్‌ల కోసం ఎవరికీ డబ్బు పంపవద్దు. చెక్అవుట్ తెరిచే వరకు ధరల పేజీలోని ధరలు సమాచారం కోసం మాత్రమే.",
            "Registration is free and includes your first three interest requests. Paid checkout has not opened yet, so there is nothing to buy today and you should not send money to anyone for Mana Vivaha credits. The prices on the pricing page are shown for information only until checkout opens."
          )}
        </p>
      </Section>

      <Section title={t("మేము చెప్పుకోనివి", "What we do not claim")}>
        <ul>
          <li>
            {t(
              "ఇక్కడ ఏ బ్యాడ్జ్ అయినా ఆటోమేటిక్ గుర్తింపు చెక్ కాదు, ప్రభుత్వ డేటాబేస్ చెక్ కాదు. ఇది సభ్యుల కుటుంబం గురించిన బ్యాక్‌గ్రౌండ్ వెరిఫికేషన్ కూడా కాదు.",
              "No badge here is an automatic identity check or a government database check, and none of it is a background verification of a member's family."
            )}
          </li>
          <li>
            {t(
              "సంబంధం కుదురుతుందని, ఎంత సమయంలో కుదురుతుందని, ఎన్ని పరిచయాలు అవుతాయని మేము హామీ ఇవ్వము.",
              "We do not promise a match, a timeline, or a number of introductions."
            )}
          </li>
          <li>
            {t(
              "సభ్యుల డేటాను అమ్మము, అద్దెకు ఇవ్వము. ఇద్దరూ ఒప్పుకునే ముందు సంప్రదింపు వివరాలు ఎవరికీ కనిపించవు.",
              "We do not sell or rent member data, and contact details are not shown to anyone before both members accept."
            )}
          </li>
        </ul>
      </Section>

      <Section title={t("సంప్రదించండి", "Contact")}>
        <p>
          {t("సైట్, ప్రొఫైల్, ఫిర్యాదు లేదా రీఫండ్ గురించి ప్రశ్నలు ఉంటే: ", "Questions about the site, a profile, a report or a refund: ")}
          <a href={`mailto:${POLICY_SUPPORT_EMAIL}`} className="font-semibold text-[#7A0C2E] underline underline-offset-2">
            {POLICY_SUPPORT_EMAIL}
          </a>
          {t(
            ". మీ డేటాను ఎలా చూసుకుంటామో గోప్యతా పేజీలో, భద్రతా సూచనలు ట్రస్ట్ & సేఫ్టీ సెంటర్‌లో ఉన్నాయి.",
            ". How we handle data is on the privacy page, and safety guidance is in the Trust & Safety Center."
          )}
        </p>
        <p className="mt-2">
          <Link href="/privacy" className="font-semibold text-[#7A0C2E] underline underline-offset-2">
            {t("గోప్యతా విధానం", "Privacy Policy")}
          </Link>
          {" · "}
          <Link href="/safety" className="font-semibold text-[#7A0C2E] underline underline-offset-2">
            {t("నమ్మకం, భద్రత కేంద్రం", "Trust & Safety Center")}
          </Link>
        </p>
      </Section>

      <p className="mt-8 text-xs text-gray-500">
        {t(
          `This page describes ${SITE_CONFIG.brandName} as it works today.`,
          `ఈ పేజీ ${SITE_CONFIG.brandName} ఈరోజు ఎలా పనిచేస్తుందో వివరిస్తుంది.`
        )}
      </p>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-6">
      <h2 className="font-bold text-[#7A0C2E] telugu">{title}</h2>
      <div className="mt-2 text-sm leading-relaxed text-gray-700 telugu [&_ul]:list-disc [&_ul]:space-y-1.5 [&_ul]:pl-5">
        {children}
      </div>
    </section>
  );
}
