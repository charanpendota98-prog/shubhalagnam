/**
 * The control-gated route policy, in one place.
 *
 * `proxy.ts` is the only place that can set a restricted route's status and its
 * `Location` without throwing inside a locale route group, and this app has two
 * root layouts with no shared one: a notFound() or redirect() thrown from a page
 * cannot be placed in either of them, so Next answers with its bare framework
 * error document (`html id="__next_error__"`, no lang attribute, no branding)
 * instead of the app's own document. That is what every restricted route used to
 * serve, in both locales.
 *
 * The tests read this same module, so a gated route is declared once and the HTTP
 * table covers it automatically. Nothing here is server-only: it is data and two
 * pure functions, no secrets, no route handlers, so a test bundle can import it.
 */

/** Dashboards that hide themselves behind a 404 once a credential fails. */
/* /admin/erasures renders the not-found document itself (requireControlPage), but it was missing
   from this list, so the proxy never set the status: the route answered 200 with a 404 body. It is
   a hidden route in everything but the declaration, so it is declared here. */
export const HIDDEN_ROUTES = ["/admin", "/admin/erasures", "/admin/photos", "/owner", "/growth", "/control/workspace"] as const;

/** The way in: it never hides, it only forwards a signed-out visitor to the login. */
export const PORTAL_ROUTES = ["/control"] as const;

/** Retired consoles: they only ever forward, session or no session. */
export const RETIRED_ROUTES = ["/control/legacy"] as const;

export type RestrictedRoutePolicy = "hidden" | "portal" | "retired";

/** Every gated route, unprefixed. Add a route here and the spec's table covers it. */
export const RESTRICTED_ROUTES: readonly string[] = [...HIDDEN_ROUTES, ...PORTAL_ROUTES, ...RETIRED_ROUTES];

/**
 * The unprefixed route a request is about, matched the way the proxy matches it:
 * the `/en` prefix is dropped, query and hash are ignored, and trailing slashes
 * are not a different route. `/en/admin/` and `/admin` are the same entry.
 */
export function restrictedRouteBase(path: string): string {
  const bare = path.split(/[?#]/)[0];
  const base = bare === "/en" ? "/" : bare.startsWith("/en/") ? bare.slice(3) : bare;
  const trimmed = base.replace(/\/+$/, "");
  return trimmed === "" ? "/" : trimmed;
}

/** Which rule governs this request, or null when it is not a restricted route. */
export function restrictedRoutePolicy(path: string): RestrictedRoutePolicy | null {
  const base = restrictedRouteBase(path);
  if ((RETIRED_ROUTES as readonly string[]).includes(base)) return "retired";
  if ((PORTAL_ROUTES as readonly string[]).includes(base)) return "portal";
  if ((HIDDEN_ROUTES as readonly string[]).includes(base)) return "hidden";
  return null;
}

/** The login route in the visitor's own language: /en/... goes to the English login. */
export function restrictedRouteLoginPath(path: string): string {
  const bare = path.split(/[?#]/)[0];
  return bare === "/en" || bare.startsWith("/en/") ? "/en/control/login" : "/control/login";
}
