"use client";

import { useState } from "react";
import { focusFieldFromSummary as focusSummaryLine } from "@/lib/summary-focus.mjs";
import {
  BLOOD_GROUPS,
  COMMUNITIES,
} from "@/lib/register-options";

/* The same file with the import where the language puts it: above the block, not inside
 * it. This is what a correct merge of the same two branches looks like. */
export function RegisterStep() {
  const [community] = useState(COMMUNITIES[0]);
  return <p onClick={() => focusSummaryLine("community")}>{community}</p>;
}
