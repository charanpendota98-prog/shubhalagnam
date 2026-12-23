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
 * If hydration never happens the guard stays on and the form keeps doing nothing, which
 * is the safe direction. A client-side navigation to /register never runs this script
 * and sets the flag on mount, so the guard cannot outlive a page it does not own.
 *
 * "Nothing" was the defect. Measured on a 4x-CPU phone profile, the gold CTA swallowed
 * taps in silence from first paint until hydration landed, and a second tap fell into
 * the same hole: no POST, no navigation, no message, page text identical. A control that
 * answers nothing reads as a broken site, so the guard now ANSWERS the tap it cancels -
 * it reveals the hint the page already ships beside the button, which says the form is
 * still being prepared and to tap again in a moment. That hint is plain markup in the
 * first response, so it also works when the client chunks never arrive at all.
 *
 * It is deliberately not a native submit with a real action: the registration POST is
 * multipart with a photo the browser has to re-encode on a canvas (prepareProfilePhoto),
 * a client-side idempotency key and a JSON result screen, and the page's contract is one
 * submit path with no navigation. A native action would fire on exactly this early tap
 * and reload the page over everything typed - the failure this guard exists to prevent.
 */
const PRE_HYDRATION_SUBMIT_GUARD = `(function(){
window.__mvRegisterFormReady=false;
document.addEventListener("submit",function(e){
  if(window.__mvRegisterFormReady)return;
  e.preventDefault();
  e.stopPropagation();
},true);
})();`;

/**
 * WHAT THE PAGE SAYS WHILE IT IS NOT READY.
 *
 * One line, in the served HTML, visible from first paint: "the form is not ready yet, wait a
 * moment and tap again". It is true for as long as the form is not ready, whether or not anyone
 * has tapped, so it needs no tap to become true and no handler to reveal it - a script failure
 * cannot turn it into silence. Hydration takes the whole block away once the form is ready.
 *
 * It carries no animation on purpose: this is the line a frustrated member reads, and a fade on
 * it would be a way of answering with nothing. The block keeps its height while hidden, so the
 * CTA does not move when it goes away.
 */


export default function RegisterPage() {
  return (
    <>
      <script dangerouslySetInnerHTML={{__html: PRE_HYDRATION_SUBMIT_GUARD}} />
      <RegisterPageClient />
    </>
  );
}
