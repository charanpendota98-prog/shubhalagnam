/**
 * Bottom navigation items — the single source for the mobile tab bar.
 *
 * The labels live here, not in the component and not in the spec, because the
 * same Telugu string in two files is how the nav gate broke once: the bar
 * rendered "ఇన్‌బాక్స్" (with a ZWNJ so the halant does not join బ) while the
 * spec asserted "ఇన్బాక్స్" without it, so exact accessible-name matching never
 * found the link. Import these labels instead of retyping them.
 */
export type BottomNavIcon = "home" | "matches" | "requests" | "payments" | "account";

export type BottomNavItem = {
  href: string;
  icon: BottomNavIcon;
  /** Telugu label, exactly as the tab bar renders it. */
  te: string;
  en: string;
};

export const BOTTOM_NAV: BottomNavItem[] = [
  { href: "/", icon: "home", te: "హోమ్", en: "Home" },
  { href: "/matches", icon: "matches", te: "సంబంధాలు", en: "Matches" },
  // The interests inbox earns the third slot: it is the daily member action.
  // Referral moved inside Account (it is a growth errand, not a daily one);
  // every route is still reachable from the Account page and the menu.
  { href: "/requests", icon: "requests", te: "ఇన్‌బాక్స్", en: "Requests" },
  { href: "/pricing", icon: "payments", te: "చెల్లింపులు", en: "Payments" },
  { href: "/me", icon: "account", te: "నా ఖాతా", en: "Account" },
];
