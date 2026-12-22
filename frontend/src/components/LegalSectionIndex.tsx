"use client";

import { useEffect, useState } from "react";

export type LegalSection = { te: string; en: string };

type Item = { id: string; label: string; number: string };

/**
 * A jump list for the long legal pages.
 *
 * Preferred form: the page passes `sections`, the same array its clauses render
 * from, and the list is part of the server-rendered HTML. That is what removes
 * the layout shift this block used to cause on every legal page: it was built
 * from the DOM after hydration, so the whole 544px block appeared once the page
 * settled.
 *
 * Legacy form: a page that passes no `sections` still gets the old DOM-derived
 * list, so a page can adopt the server-rendered form one at a time.
 *
 * On a phone the list is one collapsed row: at 390 the open index was 544px of
 * an 844px screen before the first clause, which made a policy page read as a
 * contents page. From 640 up it is the full index, open, exactly as before.
 */
function sectionId(title: string): string {
  const numbered = title.match(/^\s*(\d+)/);
  if (numbered) return `sec-${numbered[1]}`;
  const slug = title
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  return slug ? `sec-${slug}` : "";
}

function toItem(raw: string, index: number): Item {
  const title = raw.trim();
  // The heading carries its own "1." prefix. The badge shows that same number -
  // not the list position - so the index can never disagree with the heading it
  // points at; a heading with no number falls back to its position in the page.
  const own = title.match(/^(\d+)[.)]\s*/);
  return {
    id: sectionId(title),
    label: title.replace(/^\d+[.)]\s*/, ""),
    number: own ? own[1] : String(index + 1),
  };
}

function itemsFor(sections: readonly LegalSection[], te: boolean): Item[] {
  return sections
    .map((section, index) => toItem(te ? section.te : section.en, index))
    .filter((item) => item.id && item.label);
}

/** The legacy path: read the sections out of the DOM after hydration. */
function itemsFromDom(): Item[] {
  return Array.from(document.querySelectorAll<HTMLElement>("[data-legal-section]"))
    .map((node, index) => toItem(node.querySelector("h2")?.textContent || "", index))
    .filter((item) => item.id && item.label);
}

function SectionList({ items }: { items: Item[] }) {
  return (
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
  );
}

export default function LegalSectionIndex({
  te,
  pageLabel,
  sections,
}: {
  te: boolean;
  /** The page's own short name, so the collapsed row says what it hides. */
  pageLabel?: string;
  sections?: readonly LegalSection[];
}) {
  const serverItems = sections && sections.length ? itemsFor(sections, te) : null;
  const [domItems, setDomItems] = useState<Item[]>([]);

  useEffect(() => {
    if (serverItems) return;
    setDomItems(itemsFromDom());
  }, [te, serverItems]);

  const items = serverItems ?? domItems;
  if (items.length < 2) return null;

  const heading = te ? "ఈ పేజీలో" : "On this page";
  const count = `${items.length} ${te ? "విభాగాలు" : "sections"}`;

  return (
    <>
      {/* Phones: one row, so the first clause is on the first screen. Native
          details, so the links stay in the DOM for crawlers and screen readers. */}
      <details className="mt-5 rounded-2xl border border-[#7A0C2E]/15 bg-white p-3 sm:hidden">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-3 rounded text-[13px] font-bold text-[#7A0C2E] [&::-webkit-details-marker]:hidden">
          <span>
            {pageLabel || heading} · {count}
          </span>
          <span aria-hidden="true" className="text-[11px] font-bold text-slate-500">
            ▾
          </span>
        </summary>
        <p className="mt-3 text-[11px] font-bold uppercase tracking-widest text-slate-500">{heading}</p>
        <SectionList items={items} />
      </details>

      {/* Tablet and up: the index the page already had, open, unchanged. */}
      <nav
        aria-label={te ? "ఈ పేజీలోని విభాగాలు" : "Sections on this page"}
        className="mt-5 hidden rounded-2xl border border-[#7A0C2E]/15 bg-white p-3 sm:block"
      >
        <p className="text-[11px] font-bold uppercase tracking-widest text-slate-500">{heading}</p>
        <SectionList items={items} />
      </nav>
    </>
  );
}
