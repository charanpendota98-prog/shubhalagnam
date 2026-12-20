import type { Metadata } from "next";

/** English twin of the Telugu referral landing layout: same reason, same directive. */
export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default function ReferralLandingLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
