/**
 * One paging rule for the directory pages.
 *
 * These pages rendered every entry in a single document: the channel directory
 * was 29,970 pixels tall on a phone, about thirty five screens. A crawler needs
 * distinct addresses with plain links, so each page of the series is its own
 * URL, page one stays at the bare route, and every page is self-canonical.
 */
export type PageSlice<T> = {
  items: T[];
  page: number;
  perPage: number;
  totalPages: number;
  total: number;
};

export const DIRECTORY_PAGE_SIZE = 16;

/* The caste list carries a heavier entry than the other two directories, so it
   pages at twelve rather than sixteen to keep a page inside the same height. */
export const CASTES_PAGE_SIZE = 12;

export function paginate<T>(all: T[], page: number, perPage = DIRECTORY_PAGE_SIZE): PageSlice<T> {
  const total = all.length;
  const totalPages = Math.max(1, Math.ceil(total / perPage));
  const safePage = Math.min(Math.max(1, Math.trunc(page) || 1), totalPages);
  const start = (safePage - 1) * perPage;
  return { items: all.slice(start, start + perPage), page: safePage, perPage, totalPages, total };
}

/** Page one is the bare route; later pages are path segments, not query strings. */
export function pageHref(base: string, page: number): string {
  return page <= 1 ? base : `${base}/p/${page}`;
}

/** Numbered links with a gap marker, so a long series stays one readable row. */
export function pageNumbers(page: number, totalPages: number): (number | "gap")[] {
  if (totalPages <= 7) return Array.from({ length: totalPages }, (_, i) => i + 1);
  const keep = new Set([1, totalPages, page - 1, page, page + 1]);
  const out: (number | "gap")[] = [];
  for (let n = 1; n <= totalPages; n += 1) {
    if (keep.has(n)) out.push(n);
    else if (out[out.length - 1] !== "gap") out.push("gap");
  }
  return out;
}

/** The slice of entries this page shows, described the way a person would say it. */
export function pageSummary(slice: PageSlice<unknown>, te: boolean): string {
  if (slice.total === 0) return te ? "జాబితాలు లేవు" : "No entries";
  const from = (slice.page - 1) * slice.perPage + 1;
  const to = from + slice.items.length - 1;
  return te
    ? `${slice.total} లో ${from}–${to} చూపిస్తున్నాం`
    : `Showing ${from}–${to} of ${slice.total}`;
}
