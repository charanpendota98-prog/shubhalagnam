/**
 * Faith marks drawn here, not borrowed. These were emoji codepoints
 * (U+1F549 U+FE0F, U+262A U+FE0F, U+271D U+FE0F) set in the site font stack,
 * which renders differently on every Android build - the Latin cross in
 * particular can fall back to a monochrome dingbat or a tofu box. Inline SVG
 * removes the font from the question entirely and keeps the marks in the
 * site's own palette.
 *
 * Each mark sits beside a visible "Hindu / Muslim / Christian" label, so the
 * SVG is decorative: aria-hidden, and the label carries the meaning.
 */
type Kind = "hindu" | "muslim" | "christian";

export default function FaithMark({ kind, className = "h-9 w-9" }: { kind: Kind; className?: string }) {
  const common = {
    viewBox: "0 0 24 24",
    className,
    "aria-hidden": true as const,
    "data-faith-mark": kind,
    focusable: "false" as const,
  };

  if (kind === "hindu") {
    // Lotus (padma), filled to match the weight of the other two marks.
    return (
      <svg {...common} fill="currentColor">
        <path d="M12 3.2c-2.6 2.8-2.6 6.9 0 9.6 2.6-2.7 2.6-6.8 0-9.6z" />
        <path d="M12 12.6C9.2 11.9 6 12.7 4.4 15.7c2.5 1.6 5.7.7 7.6-3.1z" />
        <path d="M12 12.6c2.8-.7 6 .1 7.6 3.1-2.5 1.6-5.7.7-7.6-3.1z" />
        <path d="M5.6 17.2c1.8 2.7 11 2.7 12.8 0l-1.5-.7c-2.4 1.6-7.4 1.6-9.8 0z" />
      </svg>
    );
  }

  if (kind === "muslim") {
    // Crescent and star.
    return (
      <svg {...common} fill="currentColor">
        <path fillRule="evenodd" d="M11.6 3.4a8.6 8.6 0 1 0 0 17.2 8.6 8.6 0 0 0 0-17.2zm3.6 1.9a6.9 6.9 0 1 1 0 13.4 6.9 6.9 0 0 1 0-13.4z" />
        <path d="M18.6 6.1l.86 1.9 2.04.24-1.5 1.4.4 2.02-1.8-1.03-1.8 1.03.4-2.02-1.5-1.4 2.04-.24z" />
      </svg>
    );
  }

  // Latin cross.
  return (
    <svg {...common} fill="currentColor">
      <path d="M10.7 4.2h2.6v4.6h4.9v2.6h-4.9v8.4h-2.6v-8.4H5.8V8.8h4.9z" />
    </svg>
  );
}
