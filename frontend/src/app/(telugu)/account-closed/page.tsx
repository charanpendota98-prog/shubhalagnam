export const dynamic = "force-dynamic";

import AccountClosed from "./page-client";
import { translateMetadata } from "@/lib/locale-metadata";
import type { Metadata } from "next";

/* The title, description and canonical come from the localized table, the same table the
 * language effect reads after hydration: a page whose server title disagreed with that
 * table would have its tab title silently rewritten on mount. The noindex is this page's
 * own, not the layout's, because a closed account must never be indexed. */
export const metadata: Metadata = translateMetadata({
  robots: { index: false, follow: false },
}, "/account-closed", "te");

export default AccountClosed;
