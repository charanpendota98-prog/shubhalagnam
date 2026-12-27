/**
 * What a restricted dashboard renders when the session could not be checked.
 *
 * Not a 404 and not a login redirect: both of those are sentences about the visitor ("this page
 * does not exist", "you are not signed in"), and neither is known to be true when the backend
 * simply did not answer. This page says the one thing that is known, and offers a retry.
 *
 * No dashboard chrome: the gate exists so a stranger learns nothing about what sits behind the
 * route, and "the backend is down" must not become the way to learn it.
 */
import { headers } from "next/headers";
import ControlCheckRetry from "@/components/ControlCheckRetry";

/**
 * The language comes from the address when the proxy forwards one, because the English
 * dashboards re-export the Telugu pages and so cannot pass it as a prop. A missing header (the
 * page rendered outside the proxy) falls back to Telugu, which is the site default.
 */
export default async function SessionUnchecked({ lang }: { lang?: "te" | "en" }) {
  const forwardedPath = (await headers()).get("x-pathname") || "";
  const resolved = lang ?? (forwardedPath === "/en" || forwardedPath.startsWith("/en/") ? "en" : "te");
  const te = resolved === "te";
  return (
    <div className="mv-private-fallback mx-auto max-w-xl px-4 py-16 pb-24 text-center">
      <h1 className="mt-3 text-2xl font-extrabold text-[#7A0C2E]">
        {te ? "మీ సెషన్‌ను ఇప్పుడు నిర్ధారించలేకపోయాం" : "We could not check your session just now"}
      </h1>
      <p className="mt-2 text-slate-600">
        {te
          ? "సర్వర్ సమాధానం ఇవ్వలేదు, కాబట్టి మీరు లాగిన్ అయ్యారో లేదో మాకు తెలియదు. ఇది మీ సెషన్ ముగిసిందని కాదు, ఈ పేజీ లేదని కాదు."
          : "The server did not answer, so we cannot tell whether you are signed in. This does not mean your session ended, and it does not mean this page is missing."}
      </p>
      <ControlCheckRetry label={te ? "మళ్లీ ప్రయత్నించండి" : "Try again"} />
    </div>
  );
}
