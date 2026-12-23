// A per-member screen must never be prerendered: a build-time copy of it would be
// served from a shared cache to every visitor, signed in or not.
export const dynamic = "force-dynamic";

import { translateMetadata } from "@/lib/locale-metadata";
import type { Metadata } from "next";
import GenderConfirmClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Confirm your gender",
  description: "Settle the one detail your profile is waiting on.",
  alternates: { canonical: "https://manavivaha.in/me/gender-confirm" },
  robots: { index: false, follow: false },
}, "/me/gender-confirm", "te");

export default function GenderConfirmPage() {
  return <GenderConfirmClient />;
}
