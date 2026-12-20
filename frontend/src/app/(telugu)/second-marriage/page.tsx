import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import SecondMarriagePageClient from "./page-client";
import { loadSecondMarriageEmpty } from "@/lib/second-marriage-empty.mjs";
import Breadcrumbs, { type Crumb } from "@/components/Breadcrumbs";
import FaqBlock from "@/components/FaqBlock";
import { buildPageSeo } from "@/lib/page-seo";

export const metadata: Metadata = translateMetadata({
  title: "Second Marriage & Remarriage Profiles",
  description: "Browse member-submitted profiles for adults considering remarriage. Availability varies, profile details are not independently verified, and outcomes are not guaranteed.",
  alternates: { canonical: "https://manavivaha.in/second-marriage" },
},"/second-marriage","te");

const TRAIL: Crumb[] = [
  { en: "Home", te: "హోమ్", href: "/" },
  { en: "Second Marriage", te: "రెండో వివాహం", href: "/second-marriage"  },
];

const SEO = buildPageSeo({ key: "second_marriage", path: "/second-marriage", trail: TRAIL, vars: {} });

export default async function SecondMarriagePage() {
  // Resolved here so the empty state - and the trust statement inside it - is in the bytes.
  const initialEmpty = await loadSecondMarriageEmpty();
  return (
    <>
      {/* Structured data mirrors the questions rendered below. */}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: SEO.faqJsonLd }} />
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: SEO.crumbJsonLd }} />
      <Breadcrumbs trail={TRAIL} />
      <SecondMarriagePageClient initialEmpty={initialEmpty} />
      <FaqBlock itemsEn={SEO.faqEn} itemsTe={SEO.faqTe} />
    </>
  );
}
