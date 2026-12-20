/* Public app shell only. Member data and guarded media stay network-only. */
const VERSION = "mv-v11-2026-12-push-events";
const SHELL = ["/en", "/en/matches", "/en/register", "/en/porutham", "/en/safety", "/en/offline", "/", "/matches", "/register", "/porutham", "/safety", "/offline", "/manifest.webmanifest", "/icons/icon-192.png"];
const PUBLIC_ROOT_ASSETS = new Set(["/manifest.webmanifest", "/favicon.png", "/logo.png", "/og-image.png", "/dp-tsbride.png", "/dp-tsgroom1.png", "/next.svg", "/vercel.svg"]);
const PUBLIC_ASSET_PREFIXES = ["/_next/static/", "/icons/", "/editorial/", "/promo/"];
const isAsset = (url) => PUBLIC_ROOT_ASSETS.has(url.pathname) || PUBLIC_ASSET_PREFIXES.some((prefix) => url.pathname.startsWith(prefix));
const isShell = (url) => !url.search && SHELL.includes(url.pathname);
const mayStore = (request, response) => {
  const url = new URL(request.url);
  return request.method === "GET" && url.origin === self.location.origin &&
    (isAsset(url) || isShell(url)) && response.ok && !response.redirected &&
    !/(?:^|[,\s])(?:private|no-store)(?:$|[,\s=])/i.test(response.headers.get("Cache-Control") || "");
};
async function store(request, response) {
  if (mayStore(request, response)) {
    try { await (await caches.open(VERSION)).put(request, response.clone()); } catch { /* Cache quota must not break online use. */ }
  }
  return response;
}
async function cached(request) {
  return (await caches.open(VERSION)).match(request);
}
self.addEventListener("install", (event) => {
  event.waitUntil(Promise.all(SHELL.map(async (path) => {
    const request = new Request(new URL(path, self.location.origin), { cache: "reload" });
    try { await store(request, await fetch(request)); } catch { /* Available public shell entries can still be installed. */ }
  })).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    // Remove legacy app caches, including any guarded media stored by old workers.
    // Leave caches belonging to other applications on this origin untouched.
    await Promise.all((await caches.keys()).filter((name) => /^mv-v\d+-/.test(name) && name !== VERSION).map((name) => caches.delete(name)));
    const cache = await caches.open(VERSION);
    for (const request of await cache.keys()) {
      const response = await cache.match(request);
      if (!response || !mayStore(request, response)) await cache.delete(request);
    }
    await self.clients.claim();
  })());
});
self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (isAsset(url)) {
    event.respondWith((async () => (await cached(request)) || store(request, await fetch(request)))());
    return;
  }
  // API, voice, photos, cards, review links, RSC and every other nonnavigation
  // request use the network directly. Never replace protected bytes with HTML.
  if (request.mode !== "navigate") return;
  event.respondWith((async () => {
    try { return await store(request, await fetch(request)); }
    catch {
      const hit = isShell(url) ? await cached(request) : undefined;
      return hit || await cached(new URL(url.pathname === "/en" || url.pathname.startsWith("/en/") ? "/en/offline" : "/offline", self.location.origin).href) || Response.error();
    }
  })());
});

self.addEventListener("message", (e) => { if (e.data === "skipWaiting") self.skipWaiting(); });

/* 🔔 WEB PUSH — the payload comes from the backend event layer:
   title, body, url, icon, tag, kind, record_id. Nothing in it may name another
   member; the detail lives behind the tap, on a page that enforces who may see it. */
const safePushUrl = (value) => {
  try {
    const target = new URL(String(value || "/matches"), self.location.origin);
    // A push must never be able to open another origin. An admin key or a bug in
    // the sender would otherwise turn a notification into a phishing link.
    return target.origin === self.location.origin
      ? target.pathname + target.search + target.hash
      : "/matches";
  } catch { return "/matches"; }
};

self.addEventListener("push", (event) => {
  let d = {};
  try { d = event.data ? event.data.json() : {}; } catch { d = {}; }
  const title = d.title || "💍 మన వివాహ";
  const body = d.body || "మన వివాహ — తెరిచి చూడండి.";
  const url = safePushUrl(d.url);
  event.waitUntil(
    self.registration.showNotification(title, {
      body, icon: d.icon || "/icons/icon-192.png", badge: "/icons/icon-192.png",
      tag: d.tag || "mv-alert", requireInteraction: false,
      data: { url, kind: String(d.kind || ""), record_id: String(d.record_id || "") },
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = safePushUrl((event.notification.data && event.notification.data.url) || "/matches");
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
      for (const c of list) { if ("focus" in c) { c.navigate(url); return c.focus(); } }
      if (self.clients.openWindow) return self.clients.openWindow(url);
    })
  );
});
