"use client";

import { useState } from "react";
import {
import { focusFieldFromSummary as focusSummaryLine } from "@/lib/summary-focus.mjs";
  BLOOD_GROUPS,
  COMMUNITIES,
} from "@/lib/register-options";

/* The exact shape found at 3ed0461a in frontend/src/app/(telugu)/register/page-client.tsx:
 * a multi-line named import with a whole import statement spliced between its opening
 * brace and its first name. git reported the merge clean; next build did not. */
export function RegisterStep() {
  const [community] = useState(COMMUNITIES[0]);
  return <p onClick={() => focusSummaryLine("community")}>{community}</p>;
}
