import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import BureauPageClient from "./page-client";
import { directorySchema } from "@/lib/directory-schema";

const SCHEMA = directorySchema({
  path: "/bureau",
  name: "Marriage Bureau & Agent Plans",
  description: "Request-credit plans for marriage bureaus and agents on Mana Vivaha.",
  trail: [
    { name: "Home", item: "https://manavivaha.in/" },
    { name: "Marriage bureaus", item: "https://manavivaha.in/bureau" },
  ],
});

export const metadata: Metadata = translateMetadata({
  title: "Marriage Bureau & Agent Plans",
  description: "Review request-credit plans for marriage bureaus and agents. These plans do not include bulk registration, monthly reports, or channel posting.",
  alternates: { canonical: "https://manavivaha.in/bureau" },
},"/bureau","te");

export default function BureauPage() {
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: SCHEMA }} />
      <BureauPageClient />
    </>
  );
}
