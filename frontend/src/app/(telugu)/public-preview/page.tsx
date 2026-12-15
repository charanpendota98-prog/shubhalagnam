import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import PublicPreviewConsentPage from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Public preview consent",
  description:
    "Choose whether your profile appears to visitors who are not signed in. Only age, marital status and district are shown; contact details always need the profile owner's acceptance.",
  alternates: { canonical: "https://manavivaha.in/public-preview" },
  robots: { index: false, follow: false },
},"/public-preview","te");

export default function Page() {
  return <PublicPreviewConsentPage />;
}
