/**
 * The erasure deadline as the member's own calendar shows it.
 *
 * /privacy promises "the exact date the erasure runs", and the account page used
 * to render it as `due_at.slice(0, 10)` with "(UTC)" beside it. The wire value is
 * an instant, not a date: 2027-01-04T20:00:00+00:00 is 1:30am on 5 January in
 * IST, so the member was reading a date five and a half hours behind their own
 * clock, on the one screen where the date is the point. The label in brackets
 * told them which clock it was on, which is honest and still the wrong clock.
 *
 * So: parse the instant and format it in a named zone. A bare value with no
 * offset is UTC - that is what the stores hold - and is marked as such rather
 * than left for Date to read as local time.
 */
export function erasureDeadlineDate(iso: string, locale: string, timeZone?: string): string {
  const raw = String(iso || "").trim();
  if (!raw) return "";
  const hasZone = /([zZ]|[+-]\d{2}:?\d{2})$/.test(raw);
  const parsed = new Date(hasZone ? raw : `${raw}Z`);
  if (Number.isNaN(parsed.getTime())) return "";
  try {
    return parsed.toLocaleDateString(locale, {
      day: "numeric",
      month: "long",
      year: "numeric",
      ...(timeZone ? { timeZone } : {}),
    });
  } catch {
    return parsed.toLocaleDateString(locale, { day: "numeric", month: "long", year: "numeric" });
  }
}

/** The member's browser zone, or undefined when the runtime will not say. */
export function memberTimeZone(): string | undefined {
  try {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    return zone || undefined;
  } catch {
    return undefined;
  }
}
