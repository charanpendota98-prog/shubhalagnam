/**
 * How many profiles match a signed-out visitor's filters (MT-08).
 *
 * This is a server component on purpose. The count has to be computed in the same
 * request that renders the results area, so the number is in the HTML a visitor
 * (or a crawler) is served, and so the page needs no second round trip to fill it
 * in. The route wraps it in a Suspense boundary with an empty fallback: if the
 * backend is slow or down the visitor gets the gate card and the search box with
 * no count line, which is the state that existed before this item, rather than a
 * spinner or a zero.
 *
 * The line is the same for both languages in the served HTML, and CSS shows the
 * one that matches html[data-lang], because the server does not know which
 * language the reader chose. The number is never shown below
 * PUBLIC_COUNT_THRESHOLD: see the reason in lib/public-count.mjs.
 */
import { parseMatchFilters } from "@/lib/match-filter-query.mjs";
import { matchCountQuery, publicCountLine, publicCountCta, hasActiveFilters } from "@/lib/public-count.mjs";

const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";

type SearchParams = Record<string, string | string[] | undefined>;

export function toParams(searchParams: SearchParams): URLSearchParams {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(searchParams || {})) {
    if (typeof value === "string") params.set(key, value);
    else if (Array.isArray(value)) value.forEach((item) => params.append(key, item));
  }
  return params;
}

async function readCount(query: string): Promise<number | null> {
  try {
    const response = await fetch(`${BACKEND}/api/match-count?${query}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(4000),
    });
    if (!response.ok) return null;
    const payload = await response.json();
    const count = Number(payload?.count);
    return Number.isFinite(count) && count >= 0 ? count : null;
  } catch {
    return null;
  }
}

export default async function SignedOutMatchCount({ searchParams }: { searchParams: SearchParams }) {
  const filters = parseMatchFilters(toParams(searchParams));
  const count = await readCount(matchCountQuery(filters));
  // With no filter applied the sentence names the site rather than a filter the
  // visitor never set; the number is the same either way.
  const filtered = hasActiveFilters(filters);
  const te = publicCountLine(count, true, filtered);
  const en = publicCountLine(count, false, filtered);
  // No answer: render nothing at all, so the results area is exactly the card and
  // the search box. A "0" here would be a claim the page cannot support.
  if (te === null || en === null) return null;
  return (
    <div className="mv-surface mv-surface__body space-y-3 text-center" data-testid="signed-out-match-count">
      <p className="mv-count-line text-sm font-bold text-slate-900">
        <span className="mv-count-line__te telugu">{te}</span>
        <span className="mv-count-line__en">{en}</span>
      </p>
      <p className="text-xs text-slate-600">
        <span className="mv-count-line__te telugu">వివరాలు లాగిన్ అయిన సభ్యులకు మాత్రమే కనిపిస్తాయి.</span>
        <span className="mv-count-line__en">The profiles themselves are visible to signed-in members.</span>
      </p>
      <a
        href="/register"
        className="inline-flex min-h-11 items-center justify-center rounded-full bg-[#F2C14E] px-6 py-2.5 text-sm font-black text-[#5C0822] shadow-lg"
      >
        <span className="mv-count-line__te telugu">{publicCountCta(true)}</span>
        <span className="mv-count-line__en">{publicCountCta(false)}</span>
      </a>
    </div>
  );
}
