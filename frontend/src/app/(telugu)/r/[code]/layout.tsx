import type { Metadata } from "next";

/**
 * /r/<code> is a referral landing, and it answers 200 on purpose: an invite code that does not
 * exist still gets a page that says so - "ఆహ్వాన సంకేతం <code> చెల్లదు. మీరు సంకేతం లేకుండా
 * రిజిస్టర్ చేసుకోవచ్చు." (the invite code is invalid, you can register without one) - which is
 * the only useful thing on that page and is lost if the route 404s.
 *
 * What is wrong with it is indexability: measured on live ba9a4b5e, /r/nosuch answered 200 with
 * no robots directive, so every /r/<anything> is a URL a crawler can index. /review/<token>
 * already declares noindex for the same reason. This matches it.
 */
export const metadata: Metadata = {
  robots: { index: false, follow: false },
};

export default function ReferralLandingLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
