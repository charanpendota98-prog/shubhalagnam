/**
 * Two silhouettes that differ before a single word is read.
 *
 * The registration cards used to carry the same generic person icon, so a
 * member who does not read them saw two identical boxes and took the first -
 * which is how eight men were stored as brides. The veil and flared dress on
 * one, the square shoulders on the other, are the cue that works before
 * reading, and they are what this market's matrimony sites use.
 */
export default function GenderGlyph({ kind, className = "" }: { kind: string; className?: string }) {
  if (kind === "Bride") {
    return (
      <svg viewBox="0 0 48 48" className={className} aria-hidden="true" focusable="false" role="presentation">
        <path d="M10 22c0-9.5 6-17 14-17s14 7.5 14 17" fill="none" stroke="currentColor" strokeWidth="3.4" strokeLinecap="round" />
        <circle cx="24" cy="18" r="6.2" fill="currentColor" />
        <path d="M24 25c-5.4 0-9.5 4.4-9.5 9.5V44h19v-9.5c0-5.1-4.1-9.5-9.5-9.5z" fill="currentColor" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 48 48" className={className} aria-hidden="true" focusable="false" role="presentation">
      <circle cx="24" cy="16" r="6.4" fill="currentColor" />
      <path d="M11 44v-8c0-5.5 5.8-10 13-10s13 4.5 13 10v8z" fill="currentColor" />
    </svg>
  );
}
