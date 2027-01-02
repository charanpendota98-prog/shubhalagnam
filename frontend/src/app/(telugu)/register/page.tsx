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
 * The guard cancels a tap, but it cannot keep what the member typed: hydration replaces
 * the value of every controlled field with React's empty state, so an answer typed during
 * the same window disappears with no message - measured at 390, "Test Person" present at a
 * pre-hydration tap and empty after hydration, no navigation, no alert. The guard's own
 * sentence tells the member to wait and tap again, and by then the answer is gone. So this
 * script also records what they type, and the client's mount effect puts it back through
 * React's own handlers.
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
window.__mvPreHydrationInputs={};
function record(e){
  var el=e.target;
  if(!el||!el.form||el.form.getAttribute("aria-labelledby")!=="register-heading")return;
  if(el.tagName==="BUTTON"||el.type==="file")return;
  var key=el.getAttribute("name")||el.id;
  if(!key)return;
  // The client deletes the snapshot once it has restored it. Without this guard the
  // recorder below keeps firing on every keystroke afterwards and assigns into undefined,
  // which throws a TypeError in the page on every field of every registration.
  if(!window.__mvPreHydrationInputs)return;
  window.__mvPreHydrationInputs[key]={v:el.value,c:!!el.checked};
}
document.addEventListener("input",record,true);
document.addEventListener("change",record,true);
// Detach the recorder when the client has consumed the snapshot: after that it can never
// do anything again, and a document-level capture listener on every input and change is a
// liability rather than a no-op.
window.__mvPreHydrationStop=function(){
  document.removeEventListener("input",record,true);
  document.removeEventListener("change",record,true);
};
function hint(state){
  // One hint sits beside the quick CTA and one beside the full-registration CTA, and only
  // the rendered mode's hint is in the document. They were two elements sharing one id, so
  // getElementById answered with whichever came first; the class reaches every instance,
  // and revealing the one that is not rendered is invisible and harmless.
  var hosts=document.querySelectorAll(".mv-register-hint");
  for(var i=0;i<hosts.length;i++){
    var host=hosts[i];
    host.hidden=false;
    var waiting=host.querySelector('[data-hint="waiting"]');
    var tapped=host.querySelector('[data-hint="tapped"]');
    if(waiting)waiting.hidden=state!=="waiting";
    if(tapped)tapped.hidden=state!=="tapped";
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
 * WHEN THE HINT IS ALLOWED TO BE SEEN.
 *
 * The hint beside the CTA has to be invisible on a fast load and readable on a slow one,
 * and it has to get there without React, a timer or a second request - because the window
 * it describes is the one before any of those exist.
 *
 * So it is CSS: the "still preparing" line holds at opacity 0 for 350ms and then fades in,
 * forwards. A load that is ready inside that window never paints it at all; a slow phone
 * paints it at 350ms, which is comfortably before the 4x time-to-interactive measured on
 * this page (1323ms at 390) and comfortably after a fast load has finished. It is here in
 * the first response rather than in a stylesheet so a page whose CSS chunk fails still
 * tells the member what is happening.
 *
 * The second line is the answer to a tap the guard had to cancel, and it is deliberately
 * NOT animated: it is plain opacity 1 the moment the guard reveals it. An animation on a
 * line whose whole job is to answer a tap is a way to answer with nothing - measured
 * here, a `forwards` fade on a span that starts life `hidden` sometimes never ran, and
 * the sentence sat on the page at opacity 0. If the delayed line above ever fails to
 * animate, the member loses a reassurance and still gets the answer; if this one failed,
 * the tap would be silent again, which is the defect.
 */
const NOT_READY_HINT_STYLE = `.mv-register-hint [data-hint="waiting"]{opacity:0;animation:mv-hint-in .3s ease-out .35s forwards}
@keyframes mv-hint-in{to{opacity:1}}
@media (prefers-reduced-motion: reduce){.mv-register-hint [data-hint="waiting"]{animation:none;opacity:1}}`;

export default function RegisterPage() {
  return (
    <>
      <style dangerouslySetInnerHTML={{__html: NOT_READY_HINT_STYLE}} />
      <script dangerouslySetInnerHTML={{__html: PRE_HYDRATION_SUBMIT_GUARD}} />
      <RegisterPageClient />
    </>
  );
}
