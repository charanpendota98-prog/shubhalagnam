import {NextResponse,type NextRequest} from "next/server";
import {controlCookieName,verifyControlCookie} from "@/lib/control-session";
import {isServiceResourcePath} from "@/lib/reserved-resources.mjs";
import {hasEnglishRoute,localeHref} from "@/lib/locale-path";
import {restrictedRoutePolicy,restrictedRouteLoginPath} from "@/lib/restricted-routes";
import {casteRouteMissing} from "@/lib/caste-route-404";
import {ENTITY_MISS_TTL_MS,INTERNAL_ENTITY_PREFIX,PROBE_TIMEOUT_MS,PROFILE_NOT_FOUND,VENDOR_NOT_FOUND,classifyEntityStatus,entityProbePath} from "@/lib/entity-miss.mjs";
import {backendOrigin,backendPathFor} from "@/lib/backend-origin.mjs";

const BACKEND_URL=(process.env.BACKEND_URL||"http://127.0.0.1:8000").replace(/\/$/,"");
/** Same rule the search page applies to its own probe: a 404 that does not name a
 *  missing profile is not proof that a profile is missing. */
/** probe path -> epoch ms until which it is remembered as missing. Per instance. */
const entityMisses=new Map<string,number>();

// App Router's thrown notFound() can return an empty error shell before hydration
// with separate root layouts. Render our localized catch-all normally and set
// its real HTTP status here, without touching known pages or service resources.
// Control-gated routes. Every answer below is decided here rather than thrown from
// the page, because this app has two root layouts (one per locale route group) and
// no shared root layout: a notFound() or redirect() thrown inside a page cannot be
// placed in either one, so Next answers with its bare framework error document
// (html id="__next_error__", no lang attribute, no branding) instead of the app's
// own document. That is what every restricted route used to serve.
//
// The rules are deliberately different:
//
//   the dashboards that hide themselves (/admin, /admin/photos, /owner, /growth,
//   /control/workspace):
//     no control credential at all -> redirect to this locale's login. A visitor
//                                     who has never signed in is being asked to
//                                     sign in, not told the page does not exist.
//     a credential that fails      -> the localized not-found document the page
//                                     renders itself (lib/control-page.ts), served
//                                     with a real 404 and the page's own lang, so a
//                                     failed cookie learns nothing about the route.
// The lists themselves live in lib/restricted-routes.ts, which the HTTP table in
// tests/locale-restricted.spec.ts iterates, so a gated route is declared once.
//   the portal entrance and its retired predecessor (/control, /control/legacy):
//     anything but a verified session -> redirect to this locale's login. These
//                                     routes never hide; they are the way in, and
//                                     the retired console only ever forwarded there.
export async function proxy(request:NextRequest){
 const p=request.nextUrl.pathname;
 /* THE BACKEND ORIGIN IS RESOLVED HERE, PER REQUEST, FROM THIS PROCESS'S ENVIRONMENT.
  *
  * These paths used to be rewrites in next.config.mjs, which meant the backend origin was
  * decided by the BUILD and written into .next/routes-manifest.json. The artefact is built on
  * a CI runner against a backend on the runner's own port, so the shipped artefact named a
  * port that exists nowhere else, and the port that is right today is wrong the first time
  * the colours flip. lib/backend-origin.mjs carries the full account; this is the one place
  * the answer is used.
  *
  * The rewrite hands the request to Next's own proxy - the same code the build-time rewrite
  * used - so nothing about the request changes on the way out: method, body, cookies and the
  * headers the backend reads for rate limiting arrive exactly as they did. backend/hardening.py
  * classifies our own renders as loopback-with-no-X-Forwarded-For and a forwarded visitor by
  * the edge's X-Forwarded-For; neither of those facts is produced or removed here.
  *
  * The paths themselves are unchanged: /api carries the JSON API, /docs and /openapi.json the
  * API docs, /cards /photos /voice the media the backend serves, /metrics the operator scrape
  * that stays behind the backend's own token gate.
  */
 const upstream=backendPathFor(p);
 if(upstream){
  let origin="";
  try{origin=backendOrigin();}catch(error){
   /* Unreachable in a healthy process: src/instrumentation.ts refuses to start without an
    * origin. Kept as the per-request answer anyway, because a 503 that names the cause beats
    * a connection error to a made-up address if that guard is ever bypassed. */
   console.error("[backend-origin]",(error as Error)?.message||error);
  }
  if(!origin){
   return NextResponse.json(
    {detail:"The service is not reachable from this server right now.",code:"backend_origin_unset"},
    {status:503,headers:{"cache-control":"no-store, max-age=0, must-revalidate"}},
   );
  }
  return NextResponse.rewrite(new URL(`${origin}${upstream}${request.nextUrl.search}`));
 }
 const policy=restrictedRoutePolicy(p);
 if(policy){
  const login=new URL(restrictedRouteLoginPath(p),request.url);
  if(policy==="retired")return NextResponse.redirect(login);
  const session=request.cookies.get(controlCookieName())?.value;
  const verified=await verifyControlCookie(session);
  if(policy==="portal")return verified?NextResponse.next():NextResponse.redirect(login);
  if(!session)return NextResponse.redirect(login);
  if(!verified)return NextResponse.next({status:404});
 }
 /* THE LANGUAGE PREFERENCE MOVES THE ADDRESS OR IT DOES NOTHING.
  *
  * A member who taps the pill on a pristine page is navigated to the English address,
  * so the language they are reading is in the URL. On a page holding typed work the
  * client rewrites the address in place instead of navigating (lib/lang.tsx). What was
  * missing is the third case: a member who already chose English, arriving at a Telugu
  * address from a bookmark, a typed URL or a link somewhere else.
  *
  * That is decided here, before the document is rendered, and in one direction only.
  *  - /en is an explicit request for English. It outranks any stored preference and is
  *    never redirected, so a Telugu preference cannot turn /en into a Telugu page with
  *    an English address - the defect this exists to end.
  *  - A Telugu address is redirected to its /en twin only when the visitor prefers
  *    English AND the navigation did not come from inside the site. A same-origin link
  *    to a Telugu address is a request for Telugu, and the pill writes the cookie
  *    before it navigates, so a member who asked for Telugu is never bounced back.
  *  - THE HEADER CAN BE ABSENT. Older Safari, some in-app webviews and anything that
  *    strips it send no sec-fetch-site at all, and absent is neither "same-origin" nor
  *    "cross-site". It is treated like an entry from outside the site, so the preference
  *    applies and the address moves. That is the deliberate direction: the outcome is a
  *    URL change, never a page whose address disagrees with its text. Do not "tighten"
  *    this into a redirect that only fires when the header is present - that would
  *    silently stop moving every visitor whose browser strips it.
  *  - No English twin means no English address to move to: the page stays Telugu.
  *
  * Done here rather than in the layouts on purpose. The layouts are static server
  * components; reading cookies() in one would opt every page under it into dynamic
  * rendering, and the prerendered HTML is what a crawler and a browser without
  * JavaScript are served. The proxy runs before render, keeps those pages static, and
  * already owns this app's route-level redirects and 404s. No cookie, no redirect, so
  * the no-JavaScript and crawler answers are exactly what they were.
  */
 const englishAddress=p==="/en"||p.startsWith("/en/");
 if((request.method==="GET"||request.method==="HEAD")&&!englishAddress&&hasEnglishRoute(p)&&request.cookies.get("mv_lang")?.value==="en"&&request.headers.get("sec-fetch-site")!=="same-origin"){
  const english=new URL(localeHref(p,"en"),request.url);
  english.search=request.nextUrl.search;
  const moved=NextResponse.redirect(english,307);
  // The answer depends on a cookie, so no shared cache may keep it.
  moved.headers.set("Cache-Control","private, no-store, max-age=0, must-revalidate");
  return moved;
 }
 /* A COMMUNITY SLUG THAT IS NOT A COMMUNITY PAGE IS ANSWERED HERE, for the reason above:
  * a notFound() thrown in the page cannot be placed in either root layout, so Next serves
  * its bare error document and the 404 has no <h1> in the bytes. parseSlug is a pure
  * function over the route's own slug grammar - no network, no chance of 404ing a live
  * community - so the page can render the not-found panel normally and this sets the
  * status, exactly as the catch-all already does. Two segments or more (/castes/p/2) are
  * pagination and never match here. */
 if(casteRouteMissing(p))return NextResponse.next({status:404});
 /* ENTITY ROUTES: /vendors/{id} and /search/{id} only.
  *
  * These two families cannot be decided from local data, and a thrown notFound() cannot
  * produce a document with a body in this app (see lib/entity-miss.mjs for what was
  * measured and what was ruled out). So the existence question is answered here, once,
  * and the status comes from the proxy while the page renders the app's own document.
  *
  * Only a definitive 404 from the backend becomes a 404 here. A 500, a 502, a 503, a 429
  * or a timeout is "unknown" and passes through: a backend hiccup must never tell a
  * visitor or a crawler that a real vendor or profile does not exist. A negative is
  * remembered for ENTITY_MISS_TTL_MS (60s) and no longer, so a listing that goes live is
  * not invisible after the fact.
  */
 const probe=entityProbePath(p);
 if(probe){
  const cached=entityMisses.get(probe);
  if(cached&&cached>Date.now())return NextResponse.next({status:404});
  let state="unknown";
  try{
   /* The internal probe is credential-gated when the owner sets INTERNAL_SNAPSHOT_TOKEN, and
      an edge that never presents it would then be refused on every request: the verdict stays
      "unknown" and every missing profile renders 200 again, with no red anywhere. Send it when
      it is configured, so turning the hardening on cannot silently switch the 404 contract off. */
   const internalToken=process.env.INTERNAL_SNAPSHOT_TOKEN||"";
   const probeHeaders=probe.startsWith(INTERNAL_ENTITY_PREFIX)&&internalToken
    ?{"X-Internal-Snapshot":internalToken}:undefined;
   const res=await fetch(`${BACKEND_URL}${probe}`,{cache:"no-store",headers:probeHeaders,signal:AbortSignal.timeout(PROBE_TIMEOUT_MS)});
   if(probe.startsWith(INTERNAL_ENTITY_PREFIX)){
    /* The internal probe answers JSON {"state":"present"|"missing"|"unknown"} and carries no
       per-IP budget, so its word is the whole answer. Anything that is not exactly "missing" -
       a 403, a 500, a timeout, a body we cannot parse - stays "unknown" and passes through,
       because a backend hiccup must never tell a visitor that a real profile does not exist. */
    const verdict=res.ok?await res.json().catch(()=>null):null;
    state=verdict&&verdict.state==="missing"?"missing":"unknown";
   }else{
    const body=res.status===404?await res.text():"";
    state=classifyEntityStatus(res.status,body,probe.startsWith("/api/search/")?PROFILE_NOT_FOUND:VENDOR_NOT_FOUND);
   }
  }catch{state="unknown";}
  if(state==="missing"){
   entityMisses.set(probe,Date.now()+ENTITY_MISS_TTL_MS);
   return NextResponse.next({status:404});
  }
 }
 const service=isServiceResourcePath(p);
 const staticFile=new Set(["/favicon.ico","/favicon.png","/og-image.png","/logo.png","/vercel.svg","/next.svg","/sw.js","/manifest.webmanifest","/robots.txt","/sitemap.xml"]).has(p);
 if(!hasEnglishRoute(p) && !service && !staticFile)return NextResponse.next({status:404});
 return NextResponse.next();
}
export const config={matcher:["/((?!_next).*)"]};
