// The finish step is per-member, so it must never be prerendered into a shared
// copy: a build-time version would carry no member state at all.
export const dynamic = "force-dynamic";

import type { Metadata } from "next";
import { translateMetadata } from "@/lib/locale-metadata";
import FinishProfileClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Finish your profile",
  description: "Add the details the review needs before your profile can go for approval.",
  alternates: { canonical: "https://manavivaha.in/finish" },
  robots: { index: false, follow: false },
}, "/finish", "te");

export default function FinishProfilePage() {
  return <FinishProfileClient />;
}
