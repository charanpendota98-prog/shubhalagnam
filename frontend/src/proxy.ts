import {NextResponse,type NextRequest} from "next/server";
import {controlCookieName,verifyControlCookie} from "@/lib/control-session";
import {isServiceResourcePath} from "@/lib/reserved-resources.mjs";
import {hasEnglishRoute} from "@/lib/locale-path";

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
//   the portal entrance and its retired predecessor (/control, /control/legacy):
//     anything but a verified session -> redirect to this locale's login. These
//                                     routes never hide; they are the way in, and
//                                     the retired console only ever forwarded there.
const HIDDEN_ROUTES=new Set(["/admin","/admin/photos","/owner","/growth","/control/workspace"]);
const PORTAL_ROUTES=new Set(["/control"]);
const RETIRED_ROUTES=new Set(["/control/legacy"]);

export async function proxy(request:NextRequest){
 const p=request.nextUrl.pathname;
 const base=p==="/en"?"/":p.startsWith("/en/")?p.slice(3):p;
 if(HIDDEN_ROUTES.has(base)||PORTAL_ROUTES.has(base)||RETIRED_ROUTES.has(base)){
  const login=new URL(p.startsWith("/en/")?"/en/control/login":"/control/login",request.url);
  if(RETIRED_ROUTES.has(base))return NextResponse.redirect(login);
  const session=request.cookies.get(controlCookieName())?.value;
  const verified=await verifyControlCookie(session);
  if(PORTAL_ROUTES.has(base))return verified?NextResponse.next():NextResponse.redirect(login);
  if(!session)return NextResponse.redirect(login);
  if(!verified)return NextResponse.next({status:404});
 }
 const service=isServiceResourcePath(p);
 const staticFile=new Set(["/favicon.ico","/favicon.png","/og-image.png","/logo.png","/dp-tsbride.png","/dp-tsgroom1.png","/vercel.svg","/next.svg","/sw.js","/manifest.webmanifest","/robots.txt","/sitemap.xml"]).has(p);
 if(!hasEnglishRoute(p) && !service && !staticFile)return NextResponse.next({status:404});
 return NextResponse.next();
}
export const config={matcher:["/((?!_next).*)"]};
