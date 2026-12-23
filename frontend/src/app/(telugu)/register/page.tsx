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
document.documentElement.setAttribute("data-mv-js","1");
window.__mvRegisterFormReady=false;
function hint(state){
  var hosts=document.querySelectorAll("#mv-register-not-ready");
  for(var i=0;i<hosts.length;i++){
    hosts[i].hidden=false;
    hosts[i].setAttribute("data-state",state);
  }
}
document.addEventListener("submit",function(e){
  if(window.__mvRegisterFormReady)return;
  e.preventDefault();
  e.stopPropagation();
  window.__mvRegisterTapped=true;
  hint("tapped");
},true);
})();`;

/**
 * WHICH STATE IS THE DEFAULT, AND WHY IT IS THE ANSWER RATHER THAN THE REASSURANCE.
 *
 * The answer to a cancelled tap is visible in the served HTML by default. It is hidden only
 * once the inline guard has run and can prove a script is executing: the guard sets data-mv-js
 * on <html> and the rules below key off it. The direction matters. If the script never runs -
 * JavaScript off, a bundle blocked, a proxy that strips it - the sentence that explains why
 * nothing happened is still on the page. The other way round, the one state built to stop
 * silence becomes silence itself, which is how this was found.
 *
 * With a script running, the reassurance line holds at opacity 0 for 350ms and then fades in,
 * forwards, so a load ready inside that window never paints it and a slow phone paints it at
 * 350ms. It lives in the first response rather than a stylesheet so a page whose CSS chunk
 * fails still says what is happening.
 *
 * Both sentences sit in the same grid cell, so the box is always as tall as the taller of the
 * two in the language and width it is rendered at, and only the visible one is shown - by
 * visibility, not by removing it. The CTA therefore does not move when a tap is answered, which
 * matters because a member who taps twice is exactly the member this guard exists for: measured
 * at 390, revealing the sentence used to push the button 70px down and put the second tap on the
 * sentence instead of the button.
 *
 * The answer line is deliberately NOT animated: plain opacity 1 the moment it is shown. An
 * animation on a line whose whole job is to answer a tap is a way to answer with nothing -
 * measured, a `forwards` fade on a span that starts life `hidden` sometimes never ran and the
 * sentence sat at opacity 0.
 */
const NOT_READY_HINT_STYLE = `#mv-register-not-ready{display:grid;justify-items:center}
#mv-register-not-ready>span{grid-area:1/1}
#mv-register-not-ready [data-hint="waiting"]{visibility:hidden}
#mv-register-not-ready [data-hint="tapped"]{visibility:visible;opacity:1}
html[data-mv-js] #mv-register-not-ready [data-hint="waiting"]{visibility:visible;opacity:0;animation:mv-hint-in .3s ease-out .35s forwards}
html[data-mv-js] #mv-register-not-ready [data-hint="tapped"]{visibility:hidden}
html[data-mv-js] #mv-register-not-ready[data-state="tapped"] [data-hint="waiting"]{visibility:hidden;animation:none;opacity:0}
html[data-mv-js] #mv-register-not-ready[data-state="tapped"] [data-hint="tapped"]{visibility:visible;opacity:1}
@keyframes mv-hint-in{to{opacity:1}}
@media (prefers-reduced-motion: reduce){html[data-mv-js] #mv-register-not-ready [data-hint="waiting"]{animation:none;opacity:1}}`;

export default function RegisterPage() {
  return (
    <>
      <style dangerouslySetInnerHTML={{__html: NOT_READY_HINT_STYLE}} />
      <script dangerouslySetInnerHTML={{__html: PRE_HYDRATION_SUBMIT_GUARD}} />
      <RegisterPageClient />
    </>
  );
}
