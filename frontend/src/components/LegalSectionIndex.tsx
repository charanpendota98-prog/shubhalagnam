"use client";

export type LegalSectionItem = { id: string; label: string; number: string };

/**
 * The anchor id for a legal section, derived from its own title: "3. Fees &
 * payments" becomes sec-3, and a title with no leading number becomes a slug.
 */
export function legalSectionId(title: string): string {
  const numbered = title.match(/^\s*(\d+)/);
  if (numbered) return `sec-${numbered[1]}`;
  const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return slug ? `sec-${slug}` : "";
}

/**
 * The jump list for a legal page, built from the page's own title list so the
 * index and the sections can never disagree: both take their strings from the
 * same array, and the badge shows the heading's own number rather than the list
 * position.
 *
 * This is computed at render time rather than read out of the DOM after paint.
 * It used to query [data-legal-section] in an effect, which meant the page
 * painted without the index and then inserted it, pushing every section down by
 * its own height on every load: 0.31 of the viewport on /terms at 390. The
 * titles now live in a per-page array, so the index is in the first paint.
 */
export function legalIndexItems(titles: string[]): LegalSectionItem[] {
  return titles
    .map((title, index) => {
      const raw = title.trim();
      const own = raw.match(/^(\d+)[.)]\s*/);
      return {
        id: legalSectionId(title),
        label: raw.replace(/^\d+[.)]\s*/, ""),
        number: own ? own[1] : String(index + 1),
      };
    })
    .filter((item) => item.id && item.label);
}

/** Renders nothing on a page with fewer than two sections. */
export default function LegalSectionIndex({ te, items }: { te: boolean; items: LegalSectionItem[] }) {
  if (items.length < 2) return null;

  return (
    <nav
      data-testid="legal-section-index"
      aria-label={te ? "ఈ పేజీలోని విభాగాలు" : "Sections on this page"}
      className="mt-5 rounded-2xl border border-[#7A0C2E]/15 bg-white p-3"
    >
      <p className="text-[11px] font-bold uppercase tracking-widest text-slate-500">
        {te ? "ఈ పేజీలో" : "On this page"}
      </p>
      <ol className="mt-2 grid grid-cols-2 gap-x-4 gap-y-0.5 sm:grid-cols-3">
        {items.map((item) => (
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
