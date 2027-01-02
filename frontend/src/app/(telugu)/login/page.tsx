import {translateMetadata} from "@/lib/locale-metadata";
import type { Metadata } from "next";
import LoginPageClient from "./page-client";

export const metadata: Metadata = translateMetadata({
  title: "Member Sign In",
  description: "Sign in to your member account using a password or one-time code.",
  alternates: { canonical: "https://manavivaha.in/login" },
  robots: { index: false, follow: false },
},"/login","te");

/**
 * A tap on sign-in that lands before the page is interactive must not submit natively.
 *
 * The form has no action and no method, so a native submit is a GET of /login that reloads
 * the page and throws away the phone number and password the member just typed: measured
 * at 390, 1280 and /en/login on f1a84cf7 with the client chunks held - href became
 * /login?, there were two document requests, and both fields came back empty. Nothing told
 * the member anything.
 *
 * The empty query is not luck. None of the three controls carries a name attribute, which
 * is the ONLY reason a credential did not go into the URL, the history and every proxy log
 * on the way. That is why naming these fields - the shape that fixes the home search card -
 * would turn this into credential exposure, and why tests/login-credential-fields.spec.ts
 * asserts the absence of those names rather than leaving it to be discovered.
 *
 * This guard cancels the submit until the client says its handlers are attached. It does
 * not need to preserve anything: a cancelled submit means the values never leave the DOM,
 * which is why there is no state adoption here, unlike register. If hydration never
 * happens the guard stays on and the form keeps doing nothing, which is the safe direction.
 */
const PRE_HYDRATION_SUBMIT_GUARD = `(function(){
window.__mvLoginFormReady=false;
document.addEventListener("submit",function(e){
  if(window.__mvLoginFormReady)return;
  e.preventDefault();
  e.stopPropagation();
  var host=document.getElementById("mv-login-not-ready");
  if(host)host.hidden=false;
},true);
})();`;

export default function LoginPage() {
  return (
    <>
      <script dangerouslySetInnerHTML={{__html: PRE_HYDRATION_SUBMIT_GUARD}} />
      <LoginPageClient />
    </>
  );
}
