import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import VendorRegister from "./vendor-register-client";

export const metadata: Metadata = translateMetadata({
  title: "Wedding vendor registration",
  description:
    "List your wedding service for Telugu families on Mana Vivaha. Listings are reviewed before they appear, and a listing is not an endorsement or a guarantee of bookings.",
  alternates: { canonical: "https://manavivaha.in/vendors/register" },
  // Onboarding is the only surface that can end an empty directory, so it stays
  // indexable whether or not any listing is published yet.
  robots: { index: true, follow: true },
},"/vendors/register","te");

export default function VendorRegisterPage() {
  return <VendorRegister />;
}
