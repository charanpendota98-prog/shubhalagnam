import type { Metadata } from "next";
import { translateMetadata } from "@/lib/locale-metadata";

export const metadata: Metadata = translateMetadata(
  { robots: { index: false, follow: false } },
  "/control/login",
  "te",
);

export default function ControlLoginLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
