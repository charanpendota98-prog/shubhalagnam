import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import StoriesClient from "./stories-client";
import Breadcrumbs, { type Crumb } from "@/components/Breadcrumbs";
import FaqBlock from "@/components/FaqBlock";
import { buildPageSeo } from "@/lib/page-seo";

export const metadata: Metadata = translateMetadata({
  title: "Member Stories",
  description:
    "Members may submit a story about their Mana Vivaha experience. Stories appear after review when available. Registration includes three free interest requests; paid plans and their prices are on the pricing page.",
  alternates: { canonical: "https://manavivaha.in/stories" },
},"/stories","te");

const TRAIL: Crumb[] = [
  { en: "Home", te: "హోమ్", href: "/" },
  { en: "Member Stories", te: "సభ్యుల కథలు", href: "/stories"  },
];

const SEO = buildPageSeo({ key: "stories", path: "/stories", trail: TRAIL, vars: {} });

export default function StoriesPage() {
  return (
    <>
      {/* Structured data mirrors the questions rendered below. */}
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: SEO.faqJsonLd }} />
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: SEO.crumbJsonLd }} />
      <Breadcrumbs trail={TRAIL} />
      <StoriesClient />
      <FaqBlock itemsEn={SEO.faqEn} itemsTe={SEO.faqTe} />
    </>
  );
}
