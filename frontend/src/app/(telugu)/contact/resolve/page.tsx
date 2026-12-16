import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import ContactResolveClient from "./page-client";

/** Single-use contact QR landing. Never a searchable destination: the token is in the fragment. */
export const metadata: Metadata = translateMetadata({
  title: "సంప్రదింపు లింక్",
  description: "సభ్యుడు పంచుకున్న సంప్రదింపు QR లింక్. ఫోన్ నంబర్ ఇక్కడ చూపబడదు.",
  alternates: { canonical: "https://manavivaha.in/contact/resolve" },
  robots: { index: false, follow: false },
},"/contact/resolve","te");

export default function ContactResolvePage() {
  return <ContactResolveClient />;
}
