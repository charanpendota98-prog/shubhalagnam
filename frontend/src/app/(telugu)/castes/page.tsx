import {translateMetadata} from "@/lib/locale-metadata";
/**
 * /castes — selected community hubs with links to available channels and matches.
 * The directory is not an exhaustive or official community classification.
 */
import type { Metadata } from "next";
import CastesClient from "./castes-client";
import { FinalCta } from "@/components/HomeGrowth";
import { CASTES, buildSlug } from "@/lib/seo-pages";
import { directorySchema } from "@/lib/directory-schema";

const SCHEMA = directorySchema({
  path: "/castes",
  name: "Telugu Community Matrimony Directory",
  description: "Selected Telugu community matrimony hubs on Mana Vivaha, with separate bride and groom pages for each community.",
  trail: [
    { name: "Home", item: "https://manavivaha.in/" },
    { name: "Communities", item: "https://manavivaha.in/castes" },
  ],
  items: CASTES.flatMap((caste) => [
    { name: `${caste.name} Brides`, url: `https://manavivaha.in/castes/${buildSlug(caste.key, "bride")}` },
    { name: `${caste.name} Grooms`, url: `https://manavivaha.in/castes/${buildSlug(caste.key, "groom")}` },
  ]),
});

export const metadata: Metadata = translateMetadata({
  title: "Telugu Community Matrimony Directory | Mana Vivaha",
  description:
    "Browse selected Telugu community matrimony hubs, available profiles and listed channels. Community labels are not exhaustive; మీరే రాసుకున్న names are supported during registration. Mana Vivaha (మన వివాహ).",
  keywords: ["caste wise matrimony", "telugu caste matrimony", "reddy matrimony", "kamma matrimony",
             "mala matrimony", "madiga matrimony", "lambada matrimony", "tsap matrimony"],
  alternates: { canonical: "https://manavivaha.in/castes" },
},"/castes","te");

export default function CastesHub() {
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: SCHEMA }} />
      <CastesClient />
      <FinalCta />
    </>
  );
}
