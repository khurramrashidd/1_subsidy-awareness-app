/* SubsidySaathi service worker: the app shell is cached on install; pages are
   network-first (fresh facts) and fall back to the cached copy or /offline;
   static files are cache-first. Scheme pages you open stay readable offline. */
const VERSION = "ss-__ASSET__";  // filled in by the server: a hash of the CSS and JS, so updates reach everyone
const SHELL = ["/", "/offline", "/helplines", "/static/css/app.css?v=__ASSET__", "/static/js/app.js?v=__ASSET__",
  "/static/img/logo.svg", "/static/img/icon-192.png", "/static/img/ibtidaa-logo-card.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin || url.pathname.startsWith("/api/") || url.pathname.endsWith(".pdf")) return;
  // personal pages are never stored on the device
  if (/^\/(account|admin|me|auth)(\/|$)/.test(url.pathname)) return;
  if (url.pathname.startsWith("/static/")) {
    e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); return res;
    })));
    return;
  }
  if (req.mode === "navigate") {
    e.respondWith(fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); }
      return res;
    }).catch(() => caches.match(req).then((hit) => hit || caches.match("/offline"))));
  }
});
