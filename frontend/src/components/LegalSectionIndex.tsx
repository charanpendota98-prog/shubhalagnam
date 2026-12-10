"use client";

import { useEffect, useState } from "react";

type Item = { id: string; label: string; number: string };

/**
 * A jump list for the long legal pages. The sections are the page's own
 * <section data-legal-section> elements, so the index can never drift from the
 * copy: it is built from what rendered, not from a second hand-kept list.
 * Renders nothing until it has something to link to, and never on a page with
 * fewer than two sections.
 */
export default function LegalSectionIndex({ te }: { te: boolean }) {
  const [items, setItems] = useState<Item[]>([]);

  useEffect(() => {
    const nodes = Array.from(document.querySelectorAll<HTMLElement>("[data-legal-section]"));
    const next = nodes
      .map((node, index) => {
        const raw = (node.querySelector("h2")?.textContent || "").trim();
        // The heading carries its own "1." prefix. The badge shows that same
        // number - not the list position - so the index can never disagree with
        // the heading it points at; a heading with no number falls back to its
        // position in the page.
        const own = raw.match(/^(\d+)[.)]\s*/);
        return {
          id: node.id,
          label: raw.replace(/^\d+[.)]\s*/, ""),
          number: own ? own[1] : String(index + 1),
        };
      })
      .filter((item) => item.id && item.label);
    setItems(next);
  }, [te]);

  if (items.length < 2) return null;

  return (
    <nav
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
