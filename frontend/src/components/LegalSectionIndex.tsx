"use client";

import { useEffect, useState } from "react";

export type LegalSectionItem = { id: string; label: string; number: string };

/**
 * The one place a legal section's anchor id is derived from its heading.
 *
 * The heading carries its own "1." prefix; the index badge shows that same number
 * rather than the list position, so the index can never disagree with the heading it
 * points at. A heading with no number falls back to its position in the page.
 */
export function legalSectionId(title: string): string {
  const numbered = title.match(/^\s*(\d+)/);
  if (numbered) return `sec-${numbered[1]}`;
  const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return slug ? `sec-${slug}` : "";
}

/** Build the index from the page's own section titles, at render time. */
export function legalIndexItems(
  titles: ReadonlyArray<readonly [string, string]>,
  te: boolean,
): LegalSectionItem[] {
  return titles
    .map(([teTitle, enTitle], index) => {
      const title = te ? teTitle : enTitle;
      const own = title.match(/^(\d+)[.)]/);
      return {
        id: legalSectionId(title),
        label: title.replace(/^\d+[.)]\s*/, ""),
        number: own ? own[1] : String(index + 1),
      };
    })
    .filter((item) => item.id && item.label);
}

/**
 * A jump list for the long legal pages.
 *
 * SERVER-RENDERED, AND THAT IS THE POINT. This used to build itself from
 * `[data-legal-section]` in an effect, so the nav was absent from the served HTML and
 * appeared about 1.5 seconds after the page was readable - which pushed every section
 * below it down by its own height and scored 0.30 CLS on /terms at 390. The page now
 * passes its section titles in, so the nav is in the first byte and nothing moves when
 * the client arrives.
 *
 * The DOM scan is kept only as a fallback for a caller that passes no `items`; it can
 * still shift, so a page that wants no shift must pass them.
 */
export default function LegalSectionIndex({
  te,
  items,
}: {
  te: boolean;
  items?: LegalSectionItem[];
}) {
  const [scanned, setScanned] = useState<LegalSectionItem[]>([]);

  useEffect(() => {
    if (items && items.length > 0) return;
    const nodes = Array.from(document.querySelectorAll<HTMLElement>("[data-legal-section]"));
    const next = nodes
      .map((node, index) => {
        const raw = (node.querySelector("h2")?.textContent || "").trim();
        const own = raw.match(/^(\d+)[.)]\s*/);
        return {
          id: node.id,
          label: raw.replace(/^\d+[.)]\s*/, ""),
          number: own ? own[1] : String(index + 1),
        };
      })
      .filter((item) => item.id && item.label);
    setScanned(next);
  }, [te, items]);

  const list = items && items.length > 0 ? items : scanned;
  if (list.length < 2) return null;

  return (
    <nav
      aria-label={te ? "ఈ పేజీలోని విభాగాలు" : "Sections on this page"}
      className="mt-5 rounded-2xl border border-[#7A0C2E]/15 bg-white p-3"
    >
      <p className="text-[11px] font-bold uppercase tracking-widest text-slate-500">
        {te ? "ఈ పేజీలో" : "On this page"}
      </p>
      <ol className="mt-2 grid grid-cols-2 gap-x-4 gap-y-0.5 sm:grid-cols-3">
        {list.map((item) => (
          <li key={item.id}>
            <a
              href={`#${item.id}`}
              className="flex items-start gap-1.5 rounded py-1 text-[11px] font-semibold leading-snug text-[#7A0C2E] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#7A0C2E]"
            >
              <span
                aria-hidden="true"
                className="mt-[1px] inline-flex h-4 w-4 shrink-0 self-start items-center justify-center rounded-full bg-[#7A0C2E] text-[9px] font-black text-white"
              >
                {item.number}
              </span>
              <span>{item.label}</span>
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}
