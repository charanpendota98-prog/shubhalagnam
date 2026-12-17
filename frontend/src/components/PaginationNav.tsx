"use client";

import LocaleLink from "@/components/LocaleLink";
import { pageHref, pageNumbers } from "@/lib/pagination";
import { useLang } from "@/lib/lang";

/**
 * Plain anchors, not buttons and not infinite scroll: a crawler follows these,
 * and a reader on a slow phone can jump to any page without loading the ones in
 * between. The current page is marked with aria-current rather than colour alone.
 */
export default function PaginationNav({
  base,
  page,
  totalPages,
}: {
  base: string;
  page: number;
  totalPages: number;
}) {
  const { lang } = useLang();
  const te = lang === "te";
  if (totalPages <= 1) return null;
  const href = (n: number) => pageHref(base, n);
  const item = "inline-flex min-h-11 min-w-11 items-center justify-center rounded-xl border px-3 text-sm font-bold transition";
  const idle = `${item} border-[#7A0C2E]/20 bg-white text-[#7A0C2E] hover:bg-amber-50`;
  const current = `${item} border-[#7A0C2E] bg-[#7A0C2E] text-white`;
  return (
    <nav className="mt-6" aria-label={te ? "పేజీలు" : "Pagination"}>
      <ul className="flex flex-wrap items-center justify-center gap-2">
        {page > 1 && (
          <li>
            <LocaleLink href={href(page - 1)} rel="prev" className={idle}>
              ← {te ? "వెనుక" : "Previous"}
            </LocaleLink>
          </li>
        )}
        {pageNumbers(page, totalPages).map((n, i) =>
          n === "gap" ? (
            <li key={`gap-${i}`} aria-hidden="true" className="px-1 text-[#7A0C2E]/50">…</li>
          ) : (
            <li key={n}>
              <LocaleLink
                href={href(n)}
                aria-current={n === page ? "page" : undefined}
                aria-label={te ? `పేజీ ${n}` : `Page ${n}`}
                className={n === page ? current : idle}
              >
                {n}
              </LocaleLink>
            </li>
          ),
        )}
        {page < totalPages && (
          <li>
            <LocaleLink href={href(page + 1)} rel="next" className={idle}>
              {te ? "తర్వాత" : "Next"} →
            </LocaleLink>
          </li>
        )}
      </ul>
      <p className="mt-2 text-center text-[11px] text-gray-500">
        {te ? `పేజీ ${page} / ${totalPages}` : `Page ${page} of ${totalPages}`}
      </p>
    </nav>
  );
}
