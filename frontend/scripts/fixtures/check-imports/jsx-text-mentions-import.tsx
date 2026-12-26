/* The word in prose, and an apostrophe that must not be read as the start of a string.
 * "Import your contacts" is copy, not a statement; "Don't" is why a quote that never
 * closes on its line is text rather than a string. */
export function ContactHint() {
  return (
    <p>
      Import your contacts from your phone. Don't worry about duplicates, and don't
      import anything twice.
    </p>
  );
}
