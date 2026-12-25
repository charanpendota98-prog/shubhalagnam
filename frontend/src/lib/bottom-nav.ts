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
  /**
   * The English label the bar paints when the reader's text size would push the
   * full set past the bar, measured rather than guessed: at 200% text the five
   * full labels are 488px against 366px of room at 390, and no amount of
   * letter-spacing closes a 122px gap.
   *
   * These are whole words, not abbreviations: "Req" and "Acct" cost an older
   * reader a decode step in the one bar that exists for them. "Inbox" is the
   * name this site already gives that tab in Telugu (ఇన్‌బాక్స్), so the English
   * side is following the site rather than renaming it.
   *
   * The rule for what a screen reader is given at the short size is one
   * sentence: the accessible name must contain the word that is painted.
   *   - where the short word is a prefix of the full label (Home, Match, Pay)
   *     the full label stays the name, so it contains what is painted and says
   *     more;
   *   - where the short word replaces the label (Inbox for Requests, You for
   *     Account) the painted word is the name, because "Requests" does not
   *     contain "Inbox" and a name a voice-control user cannot see on screen is
   *     the same defect as a truncated one, from the other side.
   * A name shorter than the painted word is the failure to guard against; the
   * spec asserts containment and then the exact expected name per item.
   *
   * There is deliberately no Telugu compact set. Inventing Telugu short forms is
   * a native speaker's call, not a model's; until that naming work comes back the
   * Telugu bar keeps its wrap, which is legible today.
   */
  enCompact: string;
  /**
   * Telugu at the reader's text size. These are TRIMS the naming lane chose from
   * the site's own usage, not coinages and not abbreviations: చెల్లింపు is the
   * singular the site already uses 69 times against 5 of the plural, and ఖాతా is
   * the everyday word (75 uses against 13 of నా ఖాతా). సంబంధాలు has no short
   * form - every candidate was either a coinage or the same length - so it keeps
   * its word and the layout is what gives way.
   */
  teCompact: string;
};

export const BOTTOM_NAV: BottomNavItem[] = [
  { href: "/", icon: "home", te: "హోమ్", en: "Home", enCompact: "Home", teCompact: "హోమ్" },
  { href: "/matches", icon: "matches", te: "సంబంధాలు", en: "Matches", enCompact: "Match", teCompact: "సంబంధాలు" },
  // The interests inbox earns the third slot: it is the daily member action.
  // Referral moved inside Account (it is a growth errand, not a daily one);
  // every route is still reachable from the Account page and the menu.
  { href: "/requests", icon: "requests", te: "ఇన్‌బాక్స్", en: "Requests", enCompact: "Inbox", teCompact: "ఇన్‌బాక్స్" },
  { href: "/pricing", icon: "payments", te: "చెల్లింపులు", en: "Payments", enCompact: "Pay", teCompact: "చెల్లింపు" },
  { href: "/me", icon: "account", te: "నా ఖాతా", en: "Account", enCompact: "You", teCompact: "ఖాతా" },
];
