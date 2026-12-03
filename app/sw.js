// Offline support. The page and data are fetched from the network first (so updates appear immediately) and
// fall back to the last saved copy when offline. Icons are cache-first.
const CACHE = "signal-trader-v11";
const SHELL = ["./", "index.html", "manifest.webmanifest", "icon-192.png", "icon-512.png", "apple-touch-icon.png"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL))); self.skipWaiting(); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))));
  self.clients.claim();
});
const networkFirst = (req, key) => fetch(req).then((r) => {
  if (r.ok) { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(key || req, copy)); }
  return r;
}).catch(() => caches.match(key || req, {ignoreSearch: true}));
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  const p = url.pathname;
  if (p.endsWith("data.json")) e.respondWith(networkFirst(e.request, "data.json"));
  else if (e.request.mode === "navigate" || p.endsWith("/") || p.endsWith("index.html") || p.endsWith("manifest.webmanifest")) e.respondWith(networkFirst(e.request));
  else e.respondWith(caches.match(e.request, {ignoreSearch: true}).then((hit) => hit || networkFirst(e.request)));
});
