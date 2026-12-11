import {NextResponse,type NextRequest} from "next/server";
import {controlCookieName,verifyControlCookie} from "@/lib/control-session";
import {isServiceResourcePath} from "@/lib/reserved-resources.mjs";
import {hasEnglishRoute} from "@/lib/locale-path";

// App Router's thrown notFound() can return an empty error shell before hydration
// with separate root layouts. Render our localized catch-all normally and set
// its real HTTP status here, without touching known pages or service resources.
// Control-gated routes. The rule has two halves and they are deliberately different:
//
//   no control credential at all  -> redirect to /control/login. A visitor who has
//                                    never signed in is being asked to sign in, not
//                                    told the page does not exist.
//   a credential that fails       -> the localized not-found document, served with a
//                                    real 404 status and the page's own lang, so a
//                                    failed cookie learns nothing about the route.
//
// The pages render that document themselves (see lib/control-page.ts) because a
// thrown notFound() cannot be placed inside either root layout; this list is what
// gives the document its 404 status.
const RESTRICTED_ROUTES=new Set(["/admin","/admin/photos","/owner","/growth","/control/workspace"]);

export async function proxy(request:NextRequest){
 const p=request.nextUrl.pathname;
 const base=p==="/en"?"/":p.startsWith("/en/")?p.slice(3):p;
 if(RESTRICTED_ROUTES.has(base)){
  const session=request.cookies.get(controlCookieName())?.value;
  if(!session)return NextResponse.redirect(new URL(p.startsWith("/en/")?"/en/control/login":"/control/login",request.url));
  if(!(await verifyControlCookie(session)))return NextResponse.next({status:404});
 }
 const service=isServiceResourcePath(p);
 const staticFile=new Set(["/favicon.ico","/favicon.png","/og-image.png","/logo.png","/dp-tsbride.png","/dp-tsgroom1.png","/vercel.svg","/next.svg","/sw.js","/manifest.webmanifest","/robots.txt","/sitemap.xml"]).has(p);
 if(!hasEnglishRoute(p) && !service && !staticFile)return NextResponse.next({status:404});
 return NextResponse.next();
}
export const config={matcher:["/((?!_next).*)"]};
