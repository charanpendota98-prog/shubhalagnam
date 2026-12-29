"use client";

/**
 * The retry on the "we could not check your session" page.
 *
 * A reload is the honest retry here: the check is the proxy's first act on the next request, so
 * reloading re-runs it. It is a client component only because a reload needs a browser; the
 * sentence above it is server-rendered, so the page says what happened even with JavaScript off.
 */
export default function ControlCheckRetry({ label }: { label: string }) {
  return (
    <button
      type="button"
      onClick={() => window.location.reload()}
      className="mt-5 rounded-xl bg-[#7A0C2E] px-4 py-2 font-semibold text-white"
    >
      {label}
    </button>
  );
}
