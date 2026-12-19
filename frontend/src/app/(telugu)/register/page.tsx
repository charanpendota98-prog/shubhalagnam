import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import RegisterPageClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Create a Free Member Profile",
  description: "Register a Mana Vivaha profile with one required, private-by-default photo. Technical checks and staff review precede visibility; photo review is not identity verification. Three free interest requests are included.",
  alternates: { canonical: "https://manavivaha.in/register" },
},"/register","te");

/**
 * The registration is a real <form>, so its server HTML would let Enter do a native
 * GET of /register before React has hydrated - which reloads the page and discards
 * everything the member typed. That window is not a fast-machine footnote on the
 * phones this site is built for: hydration lands seconds after first paint.
 *
 * This inline guard closes it. It runs as part of the server HTML, before anything is
 * interactive, and swallows submit until the page sets the flag below - so before
 * hydration Enter does exactly what it did before there was a form element: nothing.
 * The flag is set by an effect in the client component, not by a timer, so "ready"
 * means the handlers are actually attached.
 *
 * If hydration never happens the guard stays on and Enter keeps doing nothing, which
 * is the safe direction. A client-side navigation to /register never runs this script
 * and sets the flag on mount, so the guard cannot outlive a page it does not own.
 */
const PRE_HYDRATION_SUBMIT_GUARD = `(function(){window.__mvRegisterFormReady=false;document.addEventListener("submit",function(e){if(!window.__mvRegisterFormReady){e.preventDefault();e.stopPropagation();}},true);})();`;

export default function RegisterPage() {
  return (
    <>
      <script dangerouslySetInnerHTML={{__html: PRE_HYDRATION_SUBMIT_GUARD}} />
      <RegisterPageClient />
    </>
  );
}
